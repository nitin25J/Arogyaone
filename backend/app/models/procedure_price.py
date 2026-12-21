"""SQLAlchemy model for CGHS Bhopal reference procedure prices."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.source import Source


class ProcedurePrice(Base):
    """CGHS Bhopal reference procedure rate list."""

    __tablename__ = "procedure_prices"
    __table_args__ = (
        CheckConstraint("cghs_sr_no > 0", name="positive_cghs_sr_no"),
        CheckConstraint(
            "non_nabh_rate IS NULL OR non_nabh_rate >= 0",
            name="non_negative_non_nabh_rate",
        ),
        CheckConstraint(
            "nabh_rate IS NULL OR nabh_rate >= 0",
            name="non_negative_nabh_rate",
        ),
        CheckConstraint(
            "(is_deleted_or_cross_ref = FALSE) OR (non_nabh_rate IS NULL AND nabh_rate IS NULL)",
            name="deleted_proc_null_rates",
        ),
        Index(
            "ix_procedure_prices_procedure_name_trgm",
            "procedure_name",
            postgresql_using="gin",
            postgresql_ops={"procedure_name": "extensions.gin_trgm_ops"},
        ),
        Index(
            "ix_procedure_prices_section_trgm",
            "section",
            postgresql_using="gin",
            postgresql_ops={"section": "extensions.gin_trgm_ops"},
        ),
    )

    procedure_id: Mapped[str] = mapped_column(Text, primary_key=True)
    cghs_sr_no: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    procedure_name: Mapped[str] = mapped_column(Text, nullable=False)
    section: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    non_nabh_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    nabh_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_deleted_or_cross_ref: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reference_classification: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source: Mapped["Source"] = relationship("Source")
