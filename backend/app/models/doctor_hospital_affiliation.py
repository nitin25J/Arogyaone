"""SQLAlchemy model for verified doctor-to-hospital affiliations."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.doctor import Doctor
    from app.models.hospital import Hospital
    from app.models.source import Source


class DoctorHospitalAffiliation(Base):
    """Verified affiliation junction table (empty until verified records exist)."""

    __tablename__ = "doctor_hospital_affiliations"
    __table_args__ = (
        UniqueConstraint("doctor_id", "hospital_id", name="doctor_hospital_pair"),
    )

    affiliation_id: Mapped[str] = mapped_column(Text, primary_key=True)
    doctor_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("doctors.doctor_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    hospital_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("hospitals.hospital_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    affiliation_source: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    doctor: Mapped["Doctor"] = relationship("Doctor", back_populates="affiliations")
    hospital: Mapped["Hospital"] = relationship("Hospital", back_populates="affiliations")
    source: Mapped["Source"] = relationship("Source")
