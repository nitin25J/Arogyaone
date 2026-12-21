"""SQLAlchemy model for authoritative canonical medical specialties."""

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.clinical_base import ClinicalTimestampMixin, LIFECYCLE_STATES_SQL

if TYPE_CHECKING:
    from app.models.clinical_source import ClinicalSource


class CanonicalSpecialty(ClinicalTimestampMixin, Base):
    """Canonical broad specialty backed by an authoritative statutory or guideline source."""

    __tablename__ = "canonical_specialties"
    __table_args__ = (
        CheckConstraint(
            f"specialty_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_specialty_status",
        ),
    )

    specialty_id: Mapped[str] = mapped_column(Text, primary_key=True)
    canonical_name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    authoritative_source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("clinical_sources.clinical_source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    authoritative_source_reference: Mapped[str] = mapped_column(Text, nullable=False)
    specialty_status: Mapped[str] = mapped_column(String(64), nullable=False)

    authoritative_source: Mapped["ClinicalSource"] = relationship("ClinicalSource")
