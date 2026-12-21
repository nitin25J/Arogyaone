"""SQLAlchemy model for verified hospital accreditations."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.hospital import Hospital
    from app.models.source import Source


class Accreditation(Base):
    """Hospital accreditations table (empty until verified records exist)."""

    __tablename__ = "accreditations"
    __table_args__ = (
        CheckConstraint(
            "valid_from IS NULL OR valid_to IS NULL OR valid_to >= valid_from",
            name="valid_date_range",
        ),
    )

    accreditation_id: Mapped[str] = mapped_column(Text, primary_key=True)
    hospital_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("hospitals.hospital_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    accreditation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    accreditation_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)

    hospital: Mapped["Hospital"] = relationship("Hospital", back_populates="accreditations")
    source: Mapped["Source"] = relationship("Source")
