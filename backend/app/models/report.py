from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, String, Table, Text, func, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

report_references = Table(
    "report_references", Base.metadata,
    Column("report_id", ForeignKey("ai_reports.id"), primary_key=True),
    Column("reference_id", ForeignKey("clinical_references.id"), primary_key=True),
)


class AIReport(Base):
    __tablename__ = "ai_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), index=True)
    report_type: Mapped[str] = mapped_column(String(64), default="risk_report")
    risk_summary: Mapped[str | None] = mapped_column(Text)
    key_findings: Mapped[list | None] = mapped_column(JSONB)
    risk_trend: Mapped[str | None] = mapped_column(Text)
    contributing_factors: Mapped[list | None] = mapped_column(JSONB)
    clinical_attention_areas: Mapped[list | None] = mapped_column(JSONB)
    recommendations_for_review: Mapped[list | None] = mapped_column(JSONB)
    clinical_references: Mapped[list | None] = mapped_column(JSONB)
    model_version: Mapped[str | None] = mapped_column(String(64))
    gemini_model: Mapped[str | None] = mapped_column(String(64))
    report_json: Mapped[dict | None] = mapped_column(JSONB)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status = Column(String(30), nullable=False, server_default="completed")
    error_message = Column(Text)
    
    status: Mapped[str] = mapped_column(String(16), default="completed", server_default="completed", index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=1, server_default="1")