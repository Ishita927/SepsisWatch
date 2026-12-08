"""API for the Add Patient and Historical Replay pages. Prefix: /api/v1/workspace"""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.live import intake, replay
from app.live.auth import current_user, user_id
from app.models import Observation, Patient, Prediction

router = APIRouter(prefix="/api/v1/workspace", tags=["workspace"])


# ----------------------------------------------------------------------------- schemas
class PatientCreate(BaseModel):
    patient_code: str | None = None
    age: float = Field(ge=0, le=120)
    gender: Literal[0, 1]
    icu_unit: str | None = Field(None, max_length=64)
    icu_admission_time: datetime | None = None


class ObservationIn(BaseModel):
    hour: int
    HR: float | None = None
    O2Sat: float | None = None
    Temp: float | None = None
    SBP: float | None = None
    MAP: float | None = None
    DBP: float | None = None
    Resp: float | None = None


class ObservationsRequest(BaseModel):
    rows: list[ObservationIn] = Field(min_length=1, max_length=500)


class ReplayStart(BaseModel):
    patient_id: int
    speed: float = Field(1.0, ge=0.25, le=10)


# ----------------------------------------------------------------------------- patients
def _row(p: Patient, stats: dict, last: dict) -> dict:
    s = stats.get(p.id, (0, None, None))
    lp = last.get(p.id)
    return {"id": p.id, "patient_code": p.patient_code, "dataset_patient_id": p.dataset_patient_id,
            "source": p.source, "age": p.age, "gender": p.gender, "icu_unit": p.icu_unit,
            "n_predictions": s[0], "first_hour": s[1], "last_hour": s[2],
            "last_risk": None if lp is None else float(lp)}


def _stats(db, ids, mv_id):
    if not ids:
        return {}, {}
    q = db.execute(select(Prediction.patient_id, func.count(), func.min(Prediction.prediction_hour),
                          func.max(Prediction.prediction_hour))
                   .where(Prediction.patient_id.in_(ids), Prediction.model_version_id == mv_id)
                   .group_by(Prediction.patient_id)).all()
    stats = {r[0]: (r[1], r[2], r[3]) for r in q}
    last = {}
    for pid, (_, _, lh) in stats.items():
        last[pid] = db.scalar(select(Prediction.risk_probability).where(
            Prediction.patient_id == pid, Prediction.prediction_hour == lh, Prediction.model_version_id == mv_id))
    return stats, last


@router.get("/patients")
def list_patients(search: str | None = None, source: Literal["live", "historical"] | None = None,
                  with_predictions: bool = False, limit: int = Query(30, le=100), offset: int = 0,
                  db: Session = Depends(get_db), user=Depends(current_user)):
    mv = intake.active_model(db)
    stmt = select(Patient)
    if search:
        like = f"%{search.strip()}%"
        conds = [Patient.patient_code.ilike(like)]
        if search.strip().isdigit():
            conds.append(Patient.dataset_patient_id == int(search.strip()))
        stmt = stmt.where(or_(*conds))
    if source:
        stmt = stmt.where(Patient.source == source)
    if with_predictions:
        stmt = stmt.where(Patient.id.in_(select(Prediction.patient_id).where(Prediction.model_version_id == mv.id)))
    pts = db.scalars(stmt.order_by(Patient.id.desc() if source == "live" else Patient.id).limit(limit).offset(offset)).all()
    stats, last = _stats(db, [p.id for p in pts], mv.id)
    return [_row(p, stats, last) for p in pts]


@router.get("/patients/{patient_id}")
def patient_summary(patient_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(404, "Patient not found.")
    mv = intake.active_model(db)
    stats, last = _stats(db, [p.id], mv.id)
    n, lo, hi = db.execute(select(func.count(), func.min(Observation.observation_hour), func.max(Observation.observation_hour))
                           .where(Observation.patient_id == p.id)).one()
    out = _row(p, stats, last)
    out.update({"observations": n, "obs_first_hour": lo, "obs_last_hour": hi, "threshold": float(mv.threshold),
                "icu_admission_time": p.icu_admission_time.isoformat() if p.icu_admission_time else None,
                "latest": intake._latest(db, p.id, mv)})
    return out


@router.post("/patients", status_code=201)
def create_patient(body: PatientCreate, db: Session = Depends(get_db), user=Depends(current_user)):
    p = intake.create_patient(db, user_id(user), patient_code=body.patient_code, age=body.age, gender=body.gender,
                              icu_unit=body.icu_unit, icu_admission_time=body.icu_admission_time)
    return {"id": p.id, "patient_code": p.patient_code}


@router.get("/patients/{patient_id}/observations")
def list_observations(patient_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    if db.get(Patient, patient_id) is None:
        raise HTTPException(404, "Patient not found.")
    rows = db.scalars(select(Observation).where(Observation.patient_id == patient_id)
                      .order_by(Observation.observation_hour).limit(500)).all()
    return [{"hour": r.observation_hour, "HR": r.heart_rate, "O2Sat": r.oxygen_saturation, "Temp": r.temperature,
             "SBP": r.systolic_bp, "MAP": r.mean_arterial_pressure, "DBP": r.diastolic_bp, "Resp": r.respiratory_rate}
            for r in rows]


@router.post("/patients/{patient_id}/observations")
def add_observations(patient_id: int, body: ObservationsRequest, db: Session = Depends(get_db),
                     user=Depends(current_user)):
    return intake.add_observations(db, user_id(user), patient_id, [r.model_dump() for r in body.rows])


@router.post("/patients/{patient_id}/predict")
def predict(patient_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    return intake.run_predictions(db, user_id(user), patient_id)


@router.get("/patients/{patient_id}/predictions")
def predictions(patient_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    """Stored predictions for charts. The actual outcome label is never returned."""
    if db.get(Patient, patient_id) is None:
        raise HTTPException(404, "Patient not found.")
    mv = intake.active_model(db)
    rows = db.execute(select(Prediction.prediction_hour, Prediction.risk_probability, Prediction.predicted_label,
                             Prediction.threshold)
                      .where(Prediction.patient_id == patient_id, Prediction.model_version_id == mv.id)
                      .order_by(Prediction.prediction_hour)).all()
    return {"threshold": float(mv.threshold),
            "points": [{"prediction_hour": r.prediction_hour, "risk_probability": float(r.risk_probability),
                        "predicted_label": int(r.predicted_label)} for r in rows]}


# ----------------------------------------------------------------------------- replay
@router.post("/replay/start")
def replay_start(body: ReplayStart, db: Session = Depends(get_db), user=Depends(current_user)):
    return replay.start(db, user_id(user), body.patient_id, body.speed)


@router.get("/replay/{session_id}")
def replay_state(session_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    return replay.get(db, user_id(user), session_id)


@router.post("/replay/{session_id}/{action}")
def replay_action(session_id: int, action: str, db: Session = Depends(get_db), user=Depends(current_user)):
    return replay.act(db, user_id(user), session_id, action)