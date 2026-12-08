import pandas as pd
from fastapi import HTTPException

from app.ml.feature_config import HOUR, PATIENT_ID
from app.ml.model_loader import ModelBundle
from app.ml.preprocessing import InsufficientHistoryError, build_windows, preprocess_history
from app.schemas.prediction_schema import PredictRequest


def request_to_frame(req: PredictRequest) -> pd.DataFrame:
    return pd.DataFrame([
        {PATIENT_ID: req.patient_id, HOUR: o.hour, "HR": o.HR, "O2Sat": o.O2Sat,
         "Temp": o.Temp, "SBP": o.SBP, "MAP": o.MAP, "DBP": o.DBP, "Resp": o.Resp,
         "Age": req.age, "Gender": req.gender}
        for o in req.observations
    ])


def build_latest_window(bundle: ModelBundle, req: PredictRequest):
    try:
        processed = preprocess_history(request_to_frame(req), bundle)
        return build_windows(processed, last_only=True)
    except InsufficientHistoryError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))