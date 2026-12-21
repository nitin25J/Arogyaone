"""SQLAlchemy model for laboratory and radiology medical services."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.diagnostic_price import DiagnosticPrice
    from app.models.source import Source


class MedicalService(Base):
    """Reference diagnostic medical services catalog."""

    __tablename__ = "medical_services"
    __table_args__ = (
        Index(
            "ix_medical_services_service_name_trgm",
            "service_name",
            postgresql_using="gin",
            postgresql_ops={"service_name": "extensions.gin_trgm_ops"},
        ),
    )

    service_id: Mapped[str] = mapped_column(Text, primary_key=True)
    service_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    service_name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    patient_guide: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source: Mapped["Source"] = relationship("Source")
    diagnostic_price: Mapped["DiagnosticPrice | None"] = relationship(
        "DiagnosticPrice",
        back_populates="service",
        uselist=False,
    )
