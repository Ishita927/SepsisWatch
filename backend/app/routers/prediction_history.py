# from fastapi import APIRouter, Depends, Query
# from sqlalchemy.orm import Session

# from app.agent.tools import PRED_HOUR, PRED_PROB
# from app.database import get_db
# from app.models import Prediction

# router = APIRouter(prefix="/api/v1", tags=["predictions"])


# @router.get("/patients/{patient_id}/predictions")
# def prediction_history(patient_id: int, limit: int = Query(200, le=1000),
#                        db: Session = Depends(get_db)):
#     rows = (db.query(Prediction).filter(Prediction.patient_id == patient_id)
#               .order_by(PRED_HOUR).limit(limit).all())
#     return [{"prediction_id": r.id,
#              "hour": getattr(r, PRED_HOUR.key),
#              "risk_probability": getattr(r, PRED_PROB.key),
#              "predicted_label": r.predicted_label,
#              "threshold": getattr(r, "threshold", None)} for r in rows]

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agent.tools import PRED_HOUR, PRED_PROB
from app.database import get_db
from app.models import Prediction

router = APIRouter(prefix="/api/v1", tags=["predictions"])


@router.get("/patients/{patient_id}/predictions")
def prediction_history(patient_id: int, limit: int = Query(200, le=1000),
                       db: Session = Depends(get_db)):
    rows = (db.query(Prediction).filter(Prediction.patient_id == patient_id)
              .order_by(PRED_HOUR).limit(limit).all())
    return [{"prediction_id": r.id,
             "hour": getattr(r, PRED_HOUR.key),
             "risk_probability": getattr(r, PRED_PROB.key),
             "predicted_label": r.predicted_label,
             "threshold": getattr(r, "threshold", None)} for r in rows]