"""SQLAlchemy model for append-only clinical review audit history."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.clinical_base import LIFECYCLE_STATES_SQL


class ClinicalReviewAuditLog(Base):
    """Append-only historical log of clinical reviews and approval state changes."""

    __tablename__ = "clinical_review_audit_log"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('canonical_specialty', 'symptom_concept', "
            "'symptom_specialty_mapping', 'emergency_red_flag_rule', "
            "'facility_specialty_code_dictionary')",
            name="valid_entity_type",
        ),
        CheckConstraint(
            f"verification_status IN ({LIFECYCLE_STATES_SQL})",
            name="valid_verification_status",
        ),
        CheckConstraint(
            "review_decision IN ('approve_source_support', 'record_clinical_review', "
            "'approve_production', 'reject_keep_unverified', 'deprecate_supersede')",
            name="valid_review_decision",
        ),
        Index(
            "ix_clinical_review_audit_log_entity_history",
            "entity_type",
            "entity_id",
            "reviewed_at",
        ),
    )

    review_id: Mapped[str] = mapped_column(Text, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    reviewer_identifier: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer_qualification: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    review_decision: Mapped[str] = mapped_column(String(64), nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
