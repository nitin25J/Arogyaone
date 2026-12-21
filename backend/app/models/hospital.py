"""SQLAlchemy model for empaneled hospitals."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.accreditation import Accreditation
    from app.models.doctor_hospital_affiliation import DoctorHospitalAffiliation
    from app.models.facility_location import FacilityLocation
    from app.models.source import Source


class Hospital(Base):
    """Empaneled hospital registry table."""

    __tablename__ = "hospitals"
    __table_args__ = (
        CheckConstraint("source_serial_no > 0", name="positive_source_serial_no"),
        Index(
            "ix_hospitals_hospital_name_trgm",
            "hospital_name",
            postgresql_using="gin",
            postgresql_ops={"hospital_name": "extensions.gin_trgm_ops"},
        ),
    )

    hospital_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source_serial_no: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    hospital_name: Mapped[str] = mapped_column(Text, nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    hospital_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    empanelment_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    hospital_contact: Mapped[str] = mapped_column(Text, nullable=False)
    application_status: Mapped[str] = mapped_column(String(100), nullable=False)
    specialities_selected: Mapped[str] = mapped_column(Text, nullable=False)
    current_specialities: Mapped[str] = mapped_column(Text, nullable=False)
    upgraded_specialities: Mapped[str | None] = mapped_column(Text, nullable=True)
    onboarded_convergence_scheme: Mapped[bool] = mapped_column(Boolean, nullable=False)
    submitted_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status_updated_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sources.source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source: Mapped["Source"] = relationship("Source")
    location: Mapped["FacilityLocation | None"] = relationship(
        "FacilityLocation",
        back_populates="hospital",
        uselist=False,
    )
    affiliations: Mapped[list["DoctorHospitalAffiliation"]] = relationship(
        "DoctorHospitalAffiliation",
        back_populates="hospital",
    )
    accreditations: Mapped[list["Accreditation"]] = relationship(
        "Accreditation",
        back_populates="hospital",
    )
