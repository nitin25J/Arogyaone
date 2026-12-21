"""SQLAlchemy model for curated clinical/patient symptom concepts."""

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.clinical_base import ClinicalTimestampMixin, LIFECYCLE_STATES_SQL

if TYPE_CHECKING:
    from app.models.clinical_source import ClinicalSource


class SymptomConcept(ClinicalTimestampMixin, Base):
    """Source-backed symptom concept for future deterministic specialty navigation."""

    __tablename__ = "symptom_concepts"
    __table_args__ = (
        UniqueConstraint("canonical_term", "language", name="symptom_term_language_pair"),
        CheckConstraint(
            f"verification_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_verification_status",
        ),
    )

    symptom_id: Mapped[str] = mapped_column(Text, primary_key=True)
    canonical_term: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    terminology_system: Mapped[str | None] = mapped_column(String(100), nullable=True)
    terminology_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="en")
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("clinical_sources.clinical_source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)

    source: Mapped["ClinicalSource"] = relationship("ClinicalSource")
