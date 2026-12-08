from fastapi import APIRouter, Depends

from app.config import settings
from app.dependencies import get_bundle
from app.ml.inference import predict_sepsis
from app.schemas.prediction_schema import PredictRequest
from app.services.prediction_service import build_latest_window

router = APIRouter(prefix="/api/v1/ml", tags=["ml"])


@router.get("/model-info")
def model_info(b=Depends(get_bundle)):
    return {
        "model_version": b.model_version, "threshold": b.threshold, "device": str(b.device),
        "checkpoint_epoch": b.checkpoint_epoch,
        "checkpoint_val_pr_auc": b.checkpoint_val_pr_auc,
        "lookback_hours": settings.lookback_hours,
    }


@router.post("/predict")
def predict(req: PredictRequest, b=Depends(get_bundle)):
    dyn, stat, meta = build_latest_window(b, req)
    result = predict_sepsis(b, dyn, stat)[0]
    result["prediction_hour"] = int(meta.iloc[0]["Prediction_Hour"])
    return result