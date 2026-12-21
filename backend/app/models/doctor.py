"""SQLAlchemy model for ABDM healthcare professionals."""

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.doctor_hospital_affiliation import DoctorHospitalAffiliation
    from app.models.source import Source


class Doctor(Base):
    """ABDM Healthcare Professionals Registry table (doctors, nurses, AYUSH, etc.)."""

    __tablename__ = "doctors"
    __table_args__ = (
        CheckConstraint(
            "registration_year IS NULL OR (registration_year >= 1900 AND registration_year <= 2100)",
            name="valid_registration_year",
        ),
        Index(
            "ix_doctors_doctor_name_trgm",
            "doctor_name",
            postgresql_using="gin",
            postgresql_ops={"doctor_name": "extensions.gin_trgm_ops"},
        ),
        Index(
            "ix_doctors_registering_council_trgm",
            "registering_council",
            postgresql_using="gin",
            postgresql_ops={"registering_council": "extensions.gin_trgm_ops"},
        ),
    )

    doctor_id: Mapped[str] = mapped_column(Text, primary_key=True)
    hp_id: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    registration_number: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    doctor_name: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    doctor_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    registering_council: Mapped[str] = mapped_column(Text, nullable=False)
    registration_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source: Mapped["Source"] = relationship("Source")
    affiliations: Mapped[list["DoctorHospitalAffiliation"]] = relationship(
        "DoctorHospitalAffiliation",
        back_populates="doctor",
    )
