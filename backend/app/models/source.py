"""SQLAlchemy model for dataset provenance sources."""

from datetime import date

from sqlalchemy import CheckConstraint, Date, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Source(Base):
    """Provenance registry representing verified external data sources."""

    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('government_registry', 'reference_tariff', 'product_mrp_list')",
            name="valid_source_type",
        ),
    )

    source_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    collection_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    pricing_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
