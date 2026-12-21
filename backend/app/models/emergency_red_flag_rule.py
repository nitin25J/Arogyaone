"""SQLAlchemy model for evidence-backed emergency red-flag rules."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.clinical_base import ClinicalTimestampMixin, LIFECYCLE_STATES_SQL

if TYPE_CHECKING:
    from app.models.clinical_source import ClinicalSource


class EmergencyRedFlagRule(ClinicalTimestampMixin, Base):
    """Schema for future clinician-approved emergency red-flag rules (empty by default)."""

    __tablename__ = "emergency_red_flag_rules"
    __table_args__ = (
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
            "(clinical_review_status IN ('clinically_reviewed', 'approved_for_production'))",
            name="production_approval_requires_clinical_review",
        ),
        CheckConstraint(
            "effective_from IS NULL OR effective_until IS NULL OR effective_until >= effective_from",
            name="valid_effective_window",
        ),
    )

    rule_id: Mapped[str] = mapped_column(Text, primary_key=True)
    rule_identifier: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    rule_description: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("clinical_sources.clinical_source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_document_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_locator: Mapped[str] = mapped_column(Text, nullable=False)
    clinical_review_status: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    source: Mapped["ClinicalSource"] = relationship("ClinicalSource")
