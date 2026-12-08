from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, case, func
from sqlalchemy.orm import Session

from app.agent.tools import PRED_HOUR, PRED_PROB
from app.database import get_db
from app.models import Patient, Prediction

router = APIRouter(prefix="/api/v1", tags=["ui-data"])


@router.get("/patients-overview")
def patients_overview(
    search: str | None = None,
    label: int | None = Query(None, ge=0, le=1),
    min_risk: float | None = Query(None, ge=0, le=1),
    icu_unit: str | None = None,
    sort: str = "risk_desc",
    skip: int = 0,
    limit: int = Query(25, le=200),
    db: Session = Depends(get_db),
):
    latest = (db.query(Prediction.patient_id.label("pid"), func.max(PRED_HOUR).label("h"))
                .group_by(Prediction.patient_id).subquery())
    q = (db.query(Patient, Prediction)
           .outerjoin(latest, latest.c.pid == Patient.id)
           .outerjoin(Prediction, and_(Prediction.patient_id == Patient.id,
                                       PRED_HOUR == latest.c.h)))
    if search:
        q = q.filter(Patient.patient_code.ilike(f"%{search}%"))
    if label is not None:
        q = q.filter(Prediction.predicted_label == label)
    if min_risk is not None:
        q = q.filter(PRED_PROB >= min_risk)
    if icu_unit and hasattr(Patient, "icu_unit"):
        q = q.filter(Patient.icu_unit == icu_unit)

    order = {
        "risk_desc": PRED_PROB.desc().nulls_last(),
        "risk_asc": PRED_PROB.asc().nulls_last(),
        "hour_desc": PRED_HOUR.desc().nulls_last(),
        "code": Patient.patient_code.asc(),
    }.get(sort, PRED_PROB.desc().nulls_last())

    total = q.count()
    rows = q.order_by(order, Patient.id).offset(skip).limit(limit).all()

    items = []
    for p, pred in rows:
        adm = getattr(p, "icu_admission_time", None)
        items.append({
            "id": p.id,
            "patient_code": p.patient_code,
            "age": getattr(p, "age", None),
            "gender": getattr(p, "gender", None),
            "icu_unit": getattr(p, "icu_unit", None),
            "icu_admission_time": adm.isoformat() if adm else None,
            "latest": None if pred is None else {
                "prediction_id": pred.id,
                "hour": getattr(pred, PRED_HOUR.key),
                "risk_probability": float(getattr(pred, PRED_PROB.key)),
                "predicted_label": pred.predicted_label,
                "threshold": float(getattr(pred, "threshold", None) or 0.33),
            },
        })
    return {"total": total, "items": items}


@router.get("/dashboard/trend")
def dashboard_trend(limit: int = Query(48, le=200), db: Session = Depends(get_db)):
    """Average model risk per prediction hour across patients."""
    rows = (db.query(PRED_HOUR.label("hour"),
                     func.avg(PRED_PROB).label("avg_risk"),
                     func.count().label("n"),
                     func.sum(case((Prediction.predicted_label == 1, 1), else_=0)).label("above"))
              .group_by(PRED_HOUR)
              .having(func.count() >= 5)   # skip noisy hours with very few patients
              .order_by(PRED_HOUR).all())
    return [{"hour": int(r.hour), "avg_risk": round(float(r.avg_risk), 4),
             "patients": int(r.n), "above_threshold": int(r.above or 0)}
            for r in rows[:limit]]


@router.get("/dashboard/recent-predictions")
def recent_predictions(limit: int = Query(10, le=50), db: Session = Depends(get_db)):
    rows = (db.query(Prediction, Patient.patient_code)
              .join(Patient, Patient.id == Prediction.patient_id)
              .order_by(Prediction.id.desc()).limit(limit).all())
    return [{"prediction_id": p.id, "patient_id": p.patient_id, "patient_code": code,
             "hour": getattr(p, PRED_HOUR.key),
             "risk_probability": float(getattr(p, PRED_PROB.key)),
             "predicted_label": p.predicted_label} for p, code in rows]