from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_bundle, get_saved_shap, get_shap
from app.ml.inference import predict_sepsis
from app.ml.shap_explainer import summarize
from app.schemas.prediction_schema import PredictRequest
from app.services.prediction_service import build_latest_window

router = APIRouter(prefix="/api/v1/explanations", tags=["explanations"])


@router.get("/saved")
def list_saved(saved: dict = Depends(get_saved_shap)):
    return [
        {"patient_id": e["patient_id"], "prediction_hour": e["prediction_hour"],
         "probability": e.get("probability"), "predicted_label": e.get("predicted_label"),
         "threshold": e.get("threshold")}
        for e in saved.values()
    ]


@router.get("/saved/{patient_id}/{prediction_hour}")
def get_saved(patient_id: int, prediction_hour: int, saved: dict = Depends(get_saved_shap)):
    exp = saved.get((patient_id, prediction_hour))
    if exp is None:
        raise HTTPException(
            status_code=404,
            detail="Detailed SHAP explanation is not available for this patient/hour "
                   "until it is calculated.",
        )
    return {k: v for k, v in exp.items() if k != "true_label"}


@router.post("/compute")
def compute(req: PredictRequest, bundle=Depends(get_bundle), shap_svc=Depends(get_shap)):
    """Predict + explain the latest hour of a patient's submitted history."""
    dyn, stat, meta = build_latest_window(bundle, req)
    prediction = predict_sepsis(bundle, dyn, stat)[0]
    d, s, _ = shap_svc.explain(dyn, stat)
    out = summarize(
        d[0], s[0], patient_id=req.patient_id,
        prediction_hour=int(meta.iloc[0]["Prediction_Hour"]),
        probability=prediction["risk_probability"], base_value=shap_svc.base_value,
    )
    out["prediction"] = prediction
    return out