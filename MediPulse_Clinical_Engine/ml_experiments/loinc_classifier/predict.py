"""Controlled CPU inference with explicit confidence-based abstention (Phase 5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

import joblib
import numpy as np

from clinical_engine.data_access.nidaankosha.normalization.text_normalizer import (
    normalize_test_name,
)


DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "models" / "loinc_logreg_v1.joblib"


@dataclass(frozen=True)
class MLCandidatePrediction:
    """Candidate LOINC prediction with abstention status (never authoritative truth)."""

    original_label: str
    normalized_label: str
    status: str  # ML_CANDIDATE | LOW_CONFIDENCE | UNRESOLVED
    top_k_candidates: List[Dict[str, object]] = field(default_factory=list)
    confidence: float = 0.0
    requires_external_verification: bool = True


class LoincCandidatePredictor:
    """CPU-only candidate LOINC ranker with confidence-based abstention."""

    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL_PATH,
        *,
        confidence_threshold: float = 0.70,
    ) -> None:
        self.model_path = Path(model_path)
        self.confidence_threshold = confidence_threshold
        self._pipeline = joblib.load(self.model_path)

    def predict(self, raw_label: str, *, top_k: int = 3) -> MLCandidatePrediction:
        norm = normalize_test_name(raw_label)
        if not norm:
            return MLCandidatePrediction(
                original_label=raw_label,
                normalized_label=norm,
                status="UNRESOLVED",
                top_k_candidates=[],
                confidence=0.0,
            )

        probs = self._pipeline.predict_proba([norm])[0]
        classes = self._pipeline.classes_
        top_idx = np.argsort(probs)[::-1][:top_k]
        candidates = [
            {"loinc": str(classes[i]), "confidence": round(float(probs[i]), 4)}
            for i in top_idx
        ]
        top_conf = float(candidates[0]["confidence"]) if candidates else 0.0
        status = "ML_CANDIDATE" if top_conf >= self.confidence_threshold else "LOW_CONFIDENCE"

        return MLCandidatePrediction(
            original_label=raw_label,
            normalized_label=norm,
            status=status,
            top_k_candidates=candidates,
            confidence=top_conf,
            requires_external_verification=True,
        )
