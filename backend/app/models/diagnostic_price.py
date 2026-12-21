"""SQLAlchemy model for diagnostic reference standard prices."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.medical_service import MedicalService
    from app.models.source import Source


class DiagnosticPrice(Base):
    """Reference standard rates linked 1:1 to medical_services."""

    __tablename__ = "diagnostic_prices"
    __table_args__ = (
        CheckConstraint("price IS NULL OR price >= 0", name="non_negative_price"),
        CheckConstraint("is_price_missing = (price IS NULL)", name="price_missing_consistency"),
    )

    diagnostic_id: Mapped[str] = mapped_column(Text, primary_key=True)
    service_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("medical_services.service_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    price_type: Mapped[str] = mapped_column(String(64), nullable=False)
    is_price_missing: Mapped[bool] = mapped_column(Boolean, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    service: Mapped["MedicalService"] = relationship(
        "MedicalService",
        back_populates="diagnostic_price",
    )
    source: Mapped["Source"] = relationship("Source")
