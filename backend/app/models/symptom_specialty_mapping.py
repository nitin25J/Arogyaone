"""SQLAlchemy model for versioned, evidence-backed symptom-to-specialty mappings."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.clinical_base import (
    ClinicalTimestampMixin,
    LIFECYCLE_STATES_SQL,
    REUSE_PERMISSION_STATES_SQL,
)

if TYPE_CHECKING:
    from app.models.canonical_specialty import CanonicalSpecialty
    from app.models.clinical_source import ClinicalSource
    from app.models.symptom_concept import SymptomConcept


class SymptomSpecialtyMapping(ClinicalTimestampMixin, Base):
    """Evidence-backed mapping between symptom_concepts and canonical_specialties."""

    __tablename__ = "symptom_specialty_mappings"
    __table_args__ = (
        UniqueConstraint(
            "symptom_id",
            "specialty_id",
            "mapping_version",
            name="symptom_specialty_version",
        ),
        CheckConstraint("mapping_version > 0", name="positive_mapping_version"),
        CheckConstraint(
            f"evidence_reuse_status IN ({REUSE_PERMISSION_STATES_SQL})",
            name="valid_evidence_reuse_status",
        ),
        CheckConstraint(
            f"clinical_review_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_clinical_review_status",
        ),
        CheckConstraint(
            f"approval_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_approval_status",
        ),
        CheckConstraint(
            "(approval_status <> 'approved_for_production') OR "
            "(evidence_reuse_status = 'permitted' AND clinical_review_status IN ('clinically_reviewed', 'approved_for_production'))",
            name="production_approval_requires_review_and_permission",
        ),
        CheckConstraint(
            "effective_from IS NULL OR effective_until IS NULL OR effective_until >= effective_from",
            name="valid_effective_window",
        ),
    )

    mapping_id: Mapped[str] = mapped_column(Text, primary_key=True)
    symptom_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("symptom_concepts.symptom_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    specialty_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("canonical_specialties.specialty_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("clinical_sources.clinical_source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_document_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_locator: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_reference: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_reuse_status: Mapped[str] = mapped_column(String(64), nullable=False)
    clinical_review_status: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    mapping_version: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    symptom: Mapped["SymptomConcept"] = relationship("SymptomConcept")
    specialty: Mapped["CanonicalSpecialty"] = relationship("CanonicalSpecialty")
    source: Mapped["ClinicalSource"] = relationship("ClinicalSource")
