"""
Reproducible, document-grouped and unseen-name-grouped CPU training pipeline
for NidaanKosha Test-Name -> LOINC candidate ranking (Phase 5).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import polars as pl
import psutil
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

MP_ROOT = Path(__file__).resolve().parents[2]
if str(MP_ROOT) not in sys.path:
    sys.path.insert(0, str(MP_ROOT))

from clinical_engine.data_access.nidaankosha.normalization import (  # noqa: E402
    NidaanKoshaMappingRepository,
    normalize_test_name,
)


RANDOM_SEED = 42
EXPERIMENT_DIR = Path(__file__).resolve().parent


def _stable_bucket(key: str) -> float:
    """Deterministic [0, 1) bucket from SHA-256 hash for leak-free group splitting."""
    digest = hashlib.sha256(key.encode("utf-8", errors="replace")).digest()
    val = int.from_bytes(digest[:8], "big")
    return val / float(2**64)


def assign_group_split(keys: List[str]) -> List[str]:
    """Assign 70% train / 15% val / 15% test strictly by group key."""
    splits: List[str] = []
    for k in keys:
        b = _stable_bucket(k)
        if b < 0.70:
            splits.append("train")
        elif b < 0.85:
            splits.append("val")
        else:
            splits.append("test")
    return splits


def _build_vectorizer() -> FeatureUnion:
    return FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=5000, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=2, max_features=8000, sublinear_tf=True)),
        ]
    )


def _top_k_accuracy(scores: np.ndarray, classes: np.ndarray, y_true: List[str], k: int = 3) -> float:
    top_idx = np.argsort(scores, axis=1)[:, -k:]
    hits = 0
    for i, label in enumerate(y_true):
        if label in classes[top_idx[i]]:
            hits += 1
    return round(hits / len(y_true), 4) if y_true else 0.0


def _evaluate_predictions(
    model_name: str,
    y_true: List[str],
    y_pred: List[str],
    scores: np.ndarray | None,
    classes: np.ndarray | None,
    *,
    train_s: float,
    infer_s: float,
    peak_rss_mb: float,
    model_size_kb: float = 0.0,
) -> Dict[str, Any]:
    acc = round(float(accuracy_score(y_true, y_pred)), 4)
    macro_f1 = round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4)
    weighted_f1 = round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4)
    macro_prec = round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4)
    macro_rec = round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4)
    top3 = _top_k_accuracy(scores, classes, y_true, k=3) if (scores is not None and classes is not None) else acc

    return {
        "model": model_name,
        "accuracy": acc,
        "top1_accuracy": acc,
        "top3_accuracy": top3,
        "macro_precision": macro_prec,
        "macro_recall": macro_rec,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "train_time_s": round(train_s, 3),
        "infer_time_s": round(infer_s, 4),
        "peak_rss_mb": round(peak_rss_mb, 2),
        "model_size_kb": round(model_size_kb, 1),
    }


def _evaluate_abstention(
    probs: np.ndarray,
    classes: np.ndarray,
    y_true: List[str],
    thresholds: Tuple[float, ...] = (0.50, 0.70, 0.85),
) -> List[Dict[str, Any]]:
    max_probs = probs.max(axis=1)
    pred_idx = probs.argmax(axis=1)
    preds = classes[pred_idx]
    out: List[Dict[str, Any]] = []
    n = len(y_true)
    for thr in thresholds:
        accepted = max_probs >= thr
        acc_count = int(accepted.sum())
        coverage = round(acc_count / n, 4) if n else 0.0
        abstention_rate = round(1.0 - coverage, 4)
        if acc_count > 0:
            accepted_prec = round(
                sum(1 for i in range(n) if accepted[i] and preds[i] == y_true[i]) / acc_count,
                4,
            )
        else:
            accepted_prec = 0.0
        out.append(
            {
                "threshold": thr,
                "coverage": coverage,
                "abstention_rate": abstention_rate,
                "accepted_precision": accepted_prec,
            }
        )
    return out


def run_experiments(*, max_docs: int = 1000) -> Dict[str, Any]:
    proc = psutil.Process(os.getpid())
    repo = NidaanKoshaMappingRepository()
    raw_dir = repo.dataset_dir / "raw"

    # Load eligible normalized_test_name -> candidate_loinc mappings
    eligible_df = (
        pl.scan_parquet(str(repo.mappings_path))
        .filter(
            pl.col("mapping_status").is_in(["EXACT_OBSERVED_MAPPING", "HIGH_CONSISTENCY_CANDIDATE"])
            & (pl.col("valid_loinc_format") == True)  # noqa: E712
        )
        .select(["normalized_test_name", "candidate_loinc"])
        .collect(engine="streaming")
    )
    eligible_map: Dict[str, str] = dict(
        zip(eligible_df["normalized_test_name"].to_list(), eligible_df["candidate_loinc"].to_list())
    )

    # Experiment 1: Document-grouped 70/15/15 sample (bounded slice from shard 0000, grouped strictly by document_id)
    obs_df = (
        pl.scan_parquet(str(raw_dir / "0000.parquet"))
        .select(["document_id", "test_name", "loinc", "unit", "specimen"])
        .filter(pl.col("document_id").is_not_null() & pl.col("test_name").is_not_null())
        .slice(0, max_docs * 60)
        .collect()
    )
    sampled_docs = set(obs_df["document_id"].unique().to_list())

    # Filter strictly to eligible ground-truth mappings
    norm_names = [normalize_test_name(t) for t in obs_df["test_name"].to_list()]
    obs_df = obs_df.with_columns(pl.Series("normalized_test_name", norm_names)).filter(
        pl.col("normalized_test_name").is_in(set(eligible_map.keys()))
    )
    # Assign verified eligible LOINC + document split
    doc_splits = assign_group_split(obs_df["document_id"].to_list())
    obs_df = obs_df.with_columns(
        pl.Series("split", doc_splits),
        pl.Series(
            "target_loinc",
            [eligible_map[n] for n in obs_df["normalized_test_name"].to_list()],
        ),
    )

    # Keep only LOINC classes appearing in train split with >= 5 occurrences for stable macro F1
    train_df = obs_df.filter(pl.col("split") == "train")
    valid_classes_df = (
        train_df.group_by("target_loinc")
        .agg(pl.len().alias("cnt"))
        .filter(pl.col("cnt") >= 5)
        .select("target_loinc")
    )
    valid_classes = set(valid_classes_df["target_loinc"].to_list())

    train_df = train_df.filter(pl.col("target_loinc").is_in(valid_classes))
    val_df = obs_df.filter((pl.col("split") == "val") & pl.col("target_loinc").is_in(valid_classes))
    test_df = obs_df.filter((pl.col("split") == "test") & pl.col("target_loinc").is_in(valid_classes))

    X_train = train_df["normalized_test_name"].to_list()
    y_train = train_df["target_loinc"].to_list()
    X_val = val_df["normalized_test_name"].to_list()
    y_val = val_df["target_loinc"].to_list()
    X_test = test_df["normalized_test_name"].to_list()
    y_test = test_df["target_loinc"].to_list()
    print(f"Exp1 split ready: train={len(X_train)}, val={len(X_val)}, test={len(X_test)}, classes={len(valid_classes)}", flush=True)

    # Save split metadata (non-PII counts & hashes)
    splits_dir = EXPERIMENT_DIR / "data_splits"
    models_dir = EXPERIMENT_DIR / "models"
    metrics_dir = EXPERIMENT_DIR / "metrics"
    for d in (splits_dir, models_dir, metrics_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Deterministic baseline on Exp 1 (train-fitted exact lookup)
    t0 = time.perf_counter()
    det_lookup = dict(zip(X_train, y_train))
    det_train_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    det_preds = [det_lookup.get(x, "__UNRESOLVED__") for x in X_test]
    det_infer_s = time.perf_counter() - t1

    exp1_results: List[Dict[str, Any]] = [
        _evaluate_predictions(
            "Deterministic Baseline (Exact Lookup)",
            y_test,
            det_preds,
            None,
            None,
            train_s=det_train_s,
            infer_s=det_infer_s,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
        )
    ]

    # Train Model A: TF-IDF + LogisticRegression
    t0 = time.perf_counter()
    lr_pipe = Pipeline(
        [
            ("tfidf", _build_vectorizer()),
            ("clf", SGDClassifier(loss="log_loss", max_iter=20, tol=1e-2, n_jobs=-1, random_state=RANDOM_SEED)),
        ]
    )
    lr_pipe.fit(X_train, y_train)
    lr_train_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    lr_probs = lr_pipe.predict_proba(X_test)
    lr_preds = lr_pipe.classes_[lr_probs.argmax(axis=1)].tolist()
    lr_infer_s = time.perf_counter() - t1
    lr_path = models_dir / "loinc_logreg_v1.joblib"
    joblib.dump(lr_pipe, lr_path, compress=3)
    exp1_results.append(
        _evaluate_predictions(
            "TF-IDF + LogisticRegression",
            y_test,
            lr_preds,
            lr_probs,
            lr_pipe.classes_,
            train_s=lr_train_s,
            infer_s=lr_infer_s,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
            model_size_kb=lr_path.stat().st_size / 1024,
        )
    )
    abstention_val = _evaluate_abstention(lr_pipe.predict_proba(X_val), lr_pipe.classes_, y_val)

    # Train Model B: TF-IDF + LinearSVC
    t0 = time.perf_counter()
    svm_pipe = Pipeline(
        [
            ("tfidf", _build_vectorizer()),
            ("clf", LinearSVC(C=1.0, random_state=RANDOM_SEED)),
        ]
    )
    svm_pipe.fit(X_train, y_train)
    svm_train_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    svm_scores = svm_pipe.decision_function(X_test)
    svm_preds = svm_pipe.classes_[svm_scores.argmax(axis=1)].tolist()
    svm_infer_s = time.perf_counter() - t1
    svm_path = models_dir / "loinc_linearsvc_v1.joblib"
    joblib.dump(svm_pipe, svm_path, compress=3)
    exp1_results.append(
        _evaluate_predictions(
            "TF-IDF + LinearSVC",
            y_test,
            svm_preds,
            svm_scores,
            svm_pipe.classes_,
            train_s=svm_train_s,
            infer_s=svm_infer_s,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
            model_size_kb=svm_path.stat().st_size / 1024,
        )
    )

    # Train Model C: TF-IDF + ComplementNB
    t0 = time.perf_counter()
    nb_pipe = Pipeline(
        [
            ("tfidf", _build_vectorizer()),
            ("clf", ComplementNB(alpha=0.5)),
        ]
    )
    nb_pipe.fit(X_train, y_train)
    nb_train_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    nb_probs = nb_pipe.predict_proba(X_test)
    nb_preds = nb_pipe.classes_[nb_probs.argmax(axis=1)].tolist()
    nb_infer_s = time.perf_counter() - t1
    exp1_results.append(
        _evaluate_predictions(
            "TF-IDF + ComplementNB",
            y_test,
            nb_preds,
            nb_probs,
            nb_pipe.classes_,
            train_s=nb_train_s,
            infer_s=nb_infer_s,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
        )
    )

    # Experiment 2: Unseen Normalized Test-Name Generalization (split by normalized_test_name!)
    # Filter to LOINCs with >= 3 distinct eligible normalized names so val/test unseen names are evaluable.
    multi_name_loincs_df = (
        eligible_df.group_by("candidate_loinc")
        .agg(pl.len().alias("n_names"))
        .filter(pl.col("n_names") >= 3)
        .select("candidate_loinc")
    )
    multi_name_loincs = set(multi_name_loincs_df["candidate_loinc"].to_list())
    unseen_pool = eligible_df.filter(pl.col("candidate_loinc").is_in(multi_name_loincs))
    name_splits = assign_group_split(unseen_pool["normalized_test_name"].to_list())
    unseen_pool = unseen_pool.with_columns(pl.Series("split", name_splits))

    u_train = unseen_pool.filter(pl.col("split") == "train")
    u_train_classes = set(u_train["candidate_loinc"].to_list())
    u_test = unseen_pool.filter(
        (pl.col("split") == "test") & pl.col("candidate_loinc").is_in(u_train_classes)
    )

    u_X_train = u_train["normalized_test_name"].to_list()
    u_y_train = u_train["candidate_loinc"].to_list()
    u_X_test = u_test["normalized_test_name"].to_list()
    u_y_test = u_test["candidate_loinc"].to_list()

    # Deterministic exact lookup on unseen names -> 0.0
    u_det_lookup = dict(zip(u_X_train, u_y_train))
    u_det_preds = [u_det_lookup.get(x, "__UNRESOLVED__") for x in u_X_test]
    exp2_results: List[Dict[str, Any]] = [
        _evaluate_predictions(
            "Deterministic Baseline (Exact Lookup)",
            u_y_test,
            u_det_preds,
            None,
            None,
            train_s=0.001,
            infer_s=0.001,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
        )
    ]

    t0 = time.perf_counter()
    u_lr = Pipeline(
        [
            ("tfidf", _build_vectorizer()),
            ("clf", SGDClassifier(loss="log_loss", max_iter=20, tol=1e-2, n_jobs=-1, random_state=RANDOM_SEED)),
        ]
    )
    u_lr.fit(u_X_train, u_y_train)
    u_lr_train_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    u_lr_probs = u_lr.predict_proba(u_X_test)
    u_lr_preds = u_lr.classes_[u_lr_probs.argmax(axis=1)].tolist()
    u_lr_infer_s = time.perf_counter() - t1
    exp2_results.append(
        _evaluate_predictions(
            "TF-IDF + LogisticRegression (Unseen Names)",
            u_y_test,
            u_lr_preds,
            u_lr_probs,
            u_lr.classes_,
            train_s=u_lr_train_s,
            infer_s=u_lr_infer_s,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
        )
    )

    t0 = time.perf_counter()
    u_svm = Pipeline(
        [
            ("tfidf", _build_vectorizer()),
            ("clf", LinearSVC(C=1.0, random_state=RANDOM_SEED)),
        ]
    )
    u_svm.fit(u_X_train, u_y_train)
    u_svm_train_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    u_svm_scores = u_svm.decision_function(u_X_test)
    u_svm_preds = u_svm.classes_[u_svm_scores.argmax(axis=1)].tolist()
    u_svm_infer_s = time.perf_counter() - t1
    exp2_results.append(
        _evaluate_predictions(
            "TF-IDF + LinearSVC (Unseen Names)",
            u_y_test,
            u_svm_preds,
            u_svm_scores,
            u_svm.classes_,
            train_s=u_svm_train_s,
            infer_s=u_svm_infer_s,
            peak_rss_mb=proc.memory_info().rss / (1024 * 1024),
        )
    )

    summary = {
        "random_seed": RANDOM_SEED,
        "experiment_1_document_grouped": {
            "sampled_documents": len(sampled_docs),
            "train_rows": len(X_train),
            "val_rows": len(X_val),
            "test_rows": len(X_test),
            "num_classes": len(valid_classes),
            "results": exp1_results,
            "val_abstention_curve": abstention_val,
        },
        "experiment_2_unseen_names": {
            "train_distinct_names": len(u_X_train),
            "test_unseen_names": len(u_X_test),
            "num_classes": len(u_train_classes),
            "results": exp2_results,
        },
    }
    (metrics_dir / "phase5_experiment_metrics.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    res = run_experiments()
    print(json.dumps(res, indent=2))
