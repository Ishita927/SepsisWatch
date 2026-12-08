from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class PredictionEvaluation(Base):
    """Ground-truth labels from the research dataset.

    Evaluation only: never an input to prediction, SHAP or report generation,
    and never returned by clinical-facing endpoints.
    """
    __tablename__ = "prediction_evaluations"

    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), primary_key=True)
    true_label: Mapped[int] = mapped_column(SmallInteger)
    source: Mapped[str] = mapped_column(String(64), default="research_test_set")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())