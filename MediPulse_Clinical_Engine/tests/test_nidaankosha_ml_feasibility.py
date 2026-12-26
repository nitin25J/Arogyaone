"""Phase 5 tests for NidaanKosha LOINC ML feasibility, leakage prevention, and abstention."""

from __future__ import annotations

import json
from pathlib import Path
import sys

MEDIPULSE_ROOT = Path(__file__).resolve().parents[1]
if str(MEDIPULSE_ROOT) not in sys.path:
    sys.path.insert(0, str(MEDIPULSE_ROOT))

from ml_experiments.loinc_classifier.predict import LoincCandidatePredictor  # noqa: E402  # pyright: ignore[reportMissingImports]
from ml_experiments.loinc_classifier.train import assign_group_split  # noqa: E402  # pyright: ignore[reportMissingImports]


EXPERIMENT_DIR = MEDIPULSE_ROOT / "ml_experiments" / "loinc_classifier"


def test_group_split_is_deterministic_and_leak_free() -> None:
    """Identical group keys must always map to the same split with zero cross-split leakage."""
    doc_ids = [f"doc_{i}" for i in range(200)] + [f"doc_{i}" for i in range(200)]
    splits_a = assign_group_split(doc_ids)
    splits_b = assign_group_split(doc_ids)
    assert splits_a == splits_b

    doc_to_splits: dict[str, set[str]] = {}
    for d, s in zip(doc_ids, splits_a):
        doc_to_splits.setdefault(d, set()).add(s)

    assert all(len(s_set) == 1 for s_set in doc_to_splits.values())
    all_splits = set(splits_a)
    assert {"train", "val", "test"}.issubset(all_splits)


def test_experiment_metrics_artifact_and_model_files_exist() -> None:
    metrics_path = EXPERIMENT_DIR / "metrics" / "phase5_experiment_metrics.json"
    assert metrics_path.is_file()
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

    exp1 = metrics["experiment_1_document_grouped"]
    assert exp1["train_rows"] > 0
    assert exp1["val_rows"] > 0
    assert exp1["test_rows"] > 0
    assert exp1["num_classes"] >= 100
    assert len(exp1["results"]) == 4

    exp2 = metrics["experiment_2_unseen_names"]
    assert exp2["test_unseen_names"] > 0
    assert exp2["results"][0]["top1_accuracy"] == 0.0  # deterministic exact match
    assert exp2["results"][1]["top1_accuracy"] > 0.80  # ML generalizes to unseen names

    assert (EXPERIMENT_DIR / "models" / "loinc_logreg_v1.joblib").is_file()
    assert (EXPERIMENT_DIR / "models" / "loinc_linearsvc_v1.joblib").is_file()


def test_cpu_predictor_abstention_topk_and_safety_flags() -> None:
    predictor = LoincCandidatePredictor(confidence_threshold=0.50)

    # Known/variant label returns top-3 candidates with requires_external_verification=True
    pred_hb = predictor.predict("Haemoglobin", top_k=3)
    assert len(pred_hb.top_k_candidates) == 3
    assert pred_hb.requires_external_verification is True
    assert pred_hb.status in ("ML_CANDIDATE", "LOW_CONFIDENCE")

    # Empty/blank label abstains as UNRESOLVED
    pred_empty = predictor.predict("   ", top_k=3)
    assert pred_empty.status == "UNRESOLVED"
    assert pred_empty.top_k_candidates == []
    assert pred_empty.confidence == 0.0

    # High abstention threshold safely demotes uncertain predictions to LOW_CONFIDENCE
    strict_predictor = LoincCandidatePredictor(confidence_threshold=0.99)
    pred_strict = strict_predictor.predict("Haemoglobin", top_k=3)
    assert pred_strict.status == "LOW_CONFIDENCE"
    assert pred_strict.requires_external_verification is True
