from datetime import datetime
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class ShapExplanation(Base):
    __tablename__ = "shap_explanations"
    __table_args__ = (
        UniqueConstraint("prediction_id", "feature_name", "aggregation_method",
                         name="uq_shap_prediction_feature_method"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), index=True)
    feature_name: Mapped[str] = mapped_column(String(64))
    feature_group: Mapped[str | None] = mapped_column(String(32))
    shap_value: Mapped[float] = mapped_column(Float)
    absolute_shap_value: Mapped[float] = mapped_column(Float)
    direction: Mapped[str] = mapped_column(String(16))
    aggregation_method: Mapped[str] = mapped_column(String(64))
    hourly_values: Mapped[list | None] = mapped_column(JSONB)   # 24 values for heatmap
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    hour_step: Mapped[int] = mapped_column(Integer)