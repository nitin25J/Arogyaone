"""SQLAlchemy model for verified external facility specialty-code definitions."""

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.clinical_base import ClinicalTimestampMixin, LIFECYCLE_STATES_SQL

if TYPE_CHECKING:
    from app.models.canonical_specialty import CanonicalSpecialty
    from app.models.clinical_source import ClinicalSource


class FacilitySpecialtyCodeDictionary(ClinicalTimestampMixin, Base):
    """Maps raw hospital scheme codes (e.g. PM-JAY HBP) only when evidence-backed."""

    __tablename__ = "facility_specialty_code_dictionary"
    __table_args__ = (
        UniqueConstraint(
            "source_system",
            "original_specialty_code",
            name="source_system_code_pair",
        ),
        CheckConstraint(
            f"verification_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_verification_status",
        ),
        CheckConstraint(
            f"approval_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_approval_status",
        ),
        CheckConstraint(
            "(approval_status <> 'approved_for_production') OR "
            "(verification_status IN ('clinically_reviewed', 'approved_for_production') AND canonical_specialty_id IS NOT NULL)",
            name="production_approval_requires_canonical_mapping",
        ),
    )

    dictionary_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source_system: Mapped[str] = mapped_column(String(64), nullable=False)
    original_specialty_code: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_specialty_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("canonical_specialties.specialty_id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("clinical_sources.clinical_source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    evidence_reference: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    canonical_specialty: Mapped["CanonicalSpecialty | None"] = relationship("CanonicalSpecialty")
    source: Mapped["ClinicalSource"] = relationship("ClinicalSource")
