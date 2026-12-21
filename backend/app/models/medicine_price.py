"""SQLAlchemy model for PMBI reference medicine MRPs."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.source import Source


class MedicinePrice(Base):
    """PMBI product list reference medicine MRPs."""

    __tablename__ = "medicine_prices"
    __table_args__ = (
        CheckConstraint("drug_code > 0", name="positive_drug_code"),
        CheckConstraint("source_sr_no > 0", name="positive_source_sr_no"),
        CheckConstraint("mrp >= 0", name="non_negative_mrp"),
        CheckConstraint("is_zero_mrp = (mrp = 0)", name="zero_mrp_consistency"),
        Index(
            "ix_medicine_prices_generic_name_trgm",
            "generic_name",
            postgresql_using="gin",
            postgresql_ops={"generic_name": "extensions.gin_trgm_ops"},
        ),
        Index(
            "ix_medicine_prices_unit_size_trgm",
            "unit_size",
            postgresql_using="gin",
            postgresql_ops={"unit_size": "extensions.gin_trgm_ops"},
        ),
    )

    drug_code: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_sr_no: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    generic_name: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    unit_size: Mapped[str] = mapped_column(String(128), nullable=False)
    mrp: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    is_zero_mrp: Mapped[bool] = mapped_column(Boolean, nullable=False)
    price_classification: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source: Mapped["Source"] = relationship("Source")
