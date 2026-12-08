from fastapi import APIRouter, Depends
from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.agent.tools import PRED_HOUR, PRED_PROB
from app.database import get_db
from app.models import AIReport, Alert, Patient, Prediction

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    latest = (db.query(Prediction.patient_id.label("pid"), func.max(PRED_HOUR).label("h"))
                .group_by(Prediction.patient_id).subquery())
    rows = (db.query(Prediction, Patient.patient_code)
              .join(latest, and_(Prediction.patient_id == latest.c.pid, PRED_HOUR == latest.c.h))
              .join(Patient, Patient.id == Prediction.patient_id).all())

    buckets = {"below_0.10": 0, "0.10_to_0.33": 0, "0.33_to_0.60": 0, "0.60_and_above": 0}
    above, scored = 0, []
    for pred, code in rows:
        p = float(getattr(pred, PRED_PROB.key))
        threshold = float(getattr(pred, "threshold", 0.33) or 0.33)
        above += p >= threshold
        key = ("below_0.10" if p < 0.10 else "0.10_to_0.33" if p < 0.33
               else "0.33_to_0.60" if p < 0.60 else "0.60_and_above")
        buckets[key] += 1
        scored.append({"patient_id": pred.patient_id, "patient_code": code,
                       "hour": getattr(pred, PRED_HOUR.key), "risk_probability": round(p, 4)})
    scored.sort(key=lambda x: x["risk_probability"], reverse=True)

    return {
        "total_patients": db.query(Patient).count(),
        "total_predictions": db.query(Prediction).count(),
        "open_alerts": db.query(Alert).filter(Alert.status == "open").count(),
        "reports_generated": db.query(AIReport).filter(AIReport.status == "completed").count(),
        "patients_above_threshold": int(above),
        "risk_distribution": buckets,
        "top_risk_patients": scored[:10],
    }