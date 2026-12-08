from datetime import datetime
from sqlalchemy import (Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index,
                        SmallInteger, String, Text, UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    version_name: Mapped[str] = mapped_column(String(64), unique=True)
    checkpoint_file: Mapped[str] = mapped_column(String(255))
    threshold: Mapped[float] = mapped_column(Float)
    lookback_hours: Mapped[int] = mapped_column(default=24)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint("patient_id", "prediction_hour", "model_version_id",
                         name="uq_prediction_patient_hour_model"),
        CheckConstraint("risk_probability between 0 and 1", name="ck_prediction_probability"),
        Index("ix_predictions_patient_hour", "patient_id", "prediction_hour"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    prediction_hour: Mapped[int]
    risk_probability: Mapped[float] = mapped_column(Float)
    predicted_label: Mapped[int] = mapped_column(SmallInteger)
    threshold: Mapped[float] = mapped_column(Float)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    true_label: Mapped[int | None] = mapped_column(SmallInteger)   # historical data only
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())