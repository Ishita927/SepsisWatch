from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, Float, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint("gender in (0,1)", name="ck_patients_gender"),
        CheckConstraint("source in ('historical','live')", name="ck_patients_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # original Patient_ID from the research dataset (historical patients only)
    dataset_patient_id: Mapped[int | None] = mapped_column(unique=True, index=True)
    age: Mapped[float | None] = mapped_column(Float)
    gender: Mapped[int | None] = mapped_column(SmallInteger)
    icu_admission_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    icu_unit: Mapped[str | None] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(16), default="live")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )