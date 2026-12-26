"""Controlled CPU-only ML candidate-ranking predictor for unresolved test names (Phase 6)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Sequence

import joblib
import numpy as np

from clinical_engine.data_access.nidaankosha.normalization.text_normalizer import (
    normalize_test_name,
)


DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[4]
    / "ml_experiments"
    / "loinc_classifier"
    / "models"
    / "loinc_linearsvc_v1.joblib"
)
DEFAULT_MODEL_VERSION = "linearsvc-v1"
UNCALIBRATED_DISCLAIMER = (
    "Scores are uncalibrated LinearSVC decision margins (not probabilities). "
    "Candidates are dataset-derived suggestions requiring external terminology verification."
)


@dataclass(frozen=True)
class MLRankedCandidate:
    """Single ranked candidate LOINC produced by the experimental ML predictor."""

    candidate_loinc: str
    rank: int
    score: float
    score_type: str
    calibration_status: str
    requires_external_verification: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MLCandidateResult:
    """Structured ML candidate-ranking result with explicit verification boundaries."""

    original_test_name: str
    normalized_test_name: str
    status: str  # ML_CANDIDATE | LOW_CONFIDENCE | UNRESOLVED | MODEL_UNAVAILABLE
    candidates: List[MLRankedCandidate] = field(default_factory=list)
    model_version: str = DEFAULT_MODEL_VERSION
    calibration_status: str = "UNCALIBRATED_DECISION_SCORE"
    disclaimer: str = UNCALIBRATED_DISCLAIMER
    requires_external_verification: bool = True
    error_reason: str | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "original_test_name": self.original_test_name,
            "normalized_test_name": self.normalized_test_name,
            "status": self.status,
            "candidates": [c.to_dict() for c in self.candidates],
            "model_version": self.model_version,
            "calibration_status": self.calibration_status,
            "disclaimer": self.disclaimer,
            "requires_external_verification": self.requires_external_verification,
            "error_reason": self.error_reason,
        }


class NidaanKoshaMLCandidatePredictor:
    """
    Optional CPU-only candidate LOINC ranker wrapping the saved Phase 5 pipeline.
    Never overwrites deterministic matches and never triggers clinical evaluation.
    """

    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL_PATH,
        *,
        model_version: str = DEFAULT_MODEL_VERSION,
        min_decision_score: float = 0.0,
    ) -> None:
        self.model_path = Path(model_path)
        self.model_version = model_version
        self.min_decision_score = min_decision_score
        self._pipeline: Any | None = None
        self._load_error: str | None = None
        self._load_model()

    def _load_model(self) -> None:
        if not self.model_path.is_file():
            self._load_error = f"Model artifact not found: {self.model_path.name}"
            return
        try:
            self._pipeline = joblib.load(self.model_path)
        except Exception as exc:
            self._pipeline = None
            self._load_error = f"Failed to load model artifact: {type(exc).__name__}"

    @property
    def is_available(self) -> bool:
        return self._pipeline is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def _scores_for_batch(self, norms: List[str]) -> tuple[np.ndarray, np.ndarray, str, str]:
        assert self._pipeline is not None
        classes = np.asarray(self._pipeline.classes_)
        if hasattr(self._pipeline, "decision_function"):
            raw = np.asarray(self._pipeline.decision_function(norms))
            if raw.ndim == 1:
                raw = raw.reshape(-1, 1)
            return raw, classes, "linear_svc_decision_score", "UNCALIBRATED_DECISION_SCORE"
        probs = np.asarray(self._pipeline.predict_proba(norms))
        return probs, classes, "model_probability", "UNDERCONFIDENT_UNCALIBRATED"

    def predict_batch(self, raw_labels: Sequence[str], *, top_k: int = 3) -> List[MLCandidateResult]:
        if not raw_labels:
            return []
        if not self.is_available:
            return [
                MLCandidateResult(
                    original_test_name=lbl,
                    normalized_test_name=normalize_test_name(lbl),
                    status="MODEL_UNAVAILABLE",
                    model_version=self.model_version,
                    error_reason=self._load_error,
                )
                for lbl in raw_labels
            ]

        norms = [normalize_test_name(lbl) for lbl in raw_labels]
        valid_indices = [i for i, n in enumerate(norms) if n]
        results: List[MLCandidateResult | None] = [None] * len(raw_labels)

        for i, lbl in enumerate(raw_labels):
            if not norms[i]:
                results[i] = MLCandidateResult(
                    original_test_name=lbl,
                    normalized_test_name="",
                    status="UNRESOLVED",
                    model_version=self.model_version,
                    error_reason="Empty normalized test name.",
                )

        if valid_indices:
            valid_norms = [norms[i] for i in valid_indices]
            scores, classes, score_type, cal_status = self._scores_for_batch(valid_norms)
            k = max(1, min(top_k, scores.shape[1]))

            for pos, orig_idx in enumerate(valid_indices):
                row_scores = scores[pos]
                top_idx = np.argsort(row_scores)[::-1][:k]
                candidates = [
                    MLRankedCandidate(
                        candidate_loinc=str(classes[c_idx]),
                        rank=rank,
                        score=round(float(row_scores[c_idx]), 4),
                        score_type=score_type,
                        calibration_status=cal_status,
                        requires_external_verification=True,
                    )
                    for rank, c_idx in enumerate(top_idx, start=1)
                ]
                top_score = candidates[0].score if candidates else float("-inf")
                status = "ML_CANDIDATE" if top_score >= self.min_decision_score else "LOW_CONFIDENCE"
                results[orig_idx] = MLCandidateResult(
                    original_test_name=raw_labels[orig_idx],
                    normalized_test_name=norms[orig_idx],
                    status=status,
                    candidates=candidates,
                    model_version=self.model_version,
                    calibration_status=cal_status,
                    disclaimer=UNCALIBRATED_DISCLAIMER,
                    requires_external_verification=True,
                )

        return [r for r in results if r is not None]

    def predict(self, raw_label: str, *, top_k: int = 3) -> MLCandidateResult:
        return self.predict_batch([raw_label], top_k=top_k)[0]
