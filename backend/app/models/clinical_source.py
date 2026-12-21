"""SQLAlchemy model for authoritative clinical sources and licensing metadata."""

from datetime import date

from sqlalchemy import CheckConstraint, Date, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.clinical_base import ClinicalTimestampMixin, REUSE_PERMISSION_STATES_SQL


class ClinicalSource(ClinicalTimestampMixin, Base):
    """Verified authoritative clinical guideline and reuse-permission metadata."""

    __tablename__ = "clinical_sources"
    __table_args__ = (
        CheckConstraint(
            f"reuse_permission_status IN ({REUSE_PERMISSION_STATES_SQL})",
            name="valid_reuse_permission_status",
        ),
        CheckConstraint(
            "source_verification_status IN ('verified', 'unverified', 'unavailable')",
            name="valid_source_verification_status",
        ),
        CheckConstraint(
            "publication_date IS NULL OR revision_date IS NULL OR revision_date >= publication_date",
            name="valid_publication_revision_dates",
        ),
    )

    clinical_source_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source_title: Mapped[str] = mapped_column(Text, nullable=False)
    issuing_organization: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    revision_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    geographic_applicability: Mapped[str] = mapped_column(String(200), nullable=False)
    intended_population: Mapped[str] = mapped_column(String(200), nullable=False)
    clinical_scope: Mapped[str] = mapped_column(Text, nullable=False)
    license_type: Mapped[str] = mapped_column(String(128), nullable=False)
    reuse_permission_status: Mapped[str] = mapped_column(String(64), nullable=False)
    source_verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
