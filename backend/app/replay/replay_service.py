from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import (
    AIReport, AuditLog, ModelVersion, Patient, Prediction,
    ReplayEvent, ReplaySession, ShapExplanation,
)

ACTIVE_STATUSES = ("running", "paused")


def _active_model(db: Session) -> ModelVersion:
    mv = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True))
                   .order_by(ModelVersion.id.desc()).limit(1))
    if mv is None:
        raise HTTPException(503, "No active model version. Run: python -m scripts.seed")
    return mv


def _conds(patient_id: int, model_id: int):
    return (Prediction.patient_id == patient_id, Prediction.model_version_id == model_id)


def _get_session(db: Session, session_id: int, user_id: int, lock: bool = False) -> ReplaySession:
    stmt = select(ReplaySession).where(ReplaySession.id == session_id,
                                       ReplaySession.user_id == user_id)
    if lock:
        stmt = stmt.with_for_update()          # prevents two rapid /next calls double-advancing
    s = db.scalar(stmt)
    if s is None:
        raise HTTPException(404, "Replay session not found")
    return s


def _event(db: Session, s: ReplaySession, event_type: str, payload: dict | None = None):
    db.add(ReplayEvent(session_id=s.id, event_hour=s.current_hour,
                       event_type=event_type, payload=payload))


def _pred_payload(p: Prediction) -> dict:
    # deliberately no true_label
    return {"risk_probability": float(p.risk_probability),
            "predicted_label": int(p.predicted_label)}


def _complete_if_last(db: Session, s: ReplaySession, model_id: int):
    more = db.scalar(select(func.count()).select_from(Prediction)
                     .where(*_conds(s.patient_id, model_id), Prediction.prediction_hour > s.current_hour))
    if not more and s.status != "completed":
        s.status = "completed"
        s.ended_at = datetime.now(timezone.utc)
        _event(db, s, "complete")


def build_state(db: Session, s: ReplaySession) -> dict:
    mv = _active_model(db)
    conds = _conds(s.patient_id, mv.id)

    total = db.scalar(select(func.count()).select_from(Prediction).where(*conds))
    position = db.scalar(select(func.count()).select_from(Prediction)
                         .where(*conds, Prediction.prediction_hour <= s.current_hour))
    first_hour, last_hour = db.execute(
        select(func.min(Prediction.prediction_hour), func.max(Prediction.prediction_hour))
        .where(*conds)).one()
    cur = db.scalar(select(Prediction).where(*conds, Prediction.prediction_hour == s.current_hour))

    has_shap = db.scalar(select(func.count()).select_from(ShapExplanation)
                         .where(ShapExplanation.prediction_id == cur.id)) > 0
    has_report = db.scalar(select(func.count()).select_from(AIReport)
                           .where(AIReport.prediction_id == cur.id)) > 0
    patient = db.get(Patient, s.patient_id)

    return {
        "session_id": s.id,
        "patient_id": s.patient_id,
        "patient_code": patient.patient_code,
        "status": s.status,
        "speed": s.speed,
        "current_hour": s.current_hour,
        "position": position,
        "total": total,
        "first_hour": first_hour,
        "last_hour": last_hour,
        "at_end": position == total,
        "model_version": mv.version_name,
        "current_prediction": {
            "prediction_id": cur.id,
            "hour": cur.prediction_hour,
            "risk_probability": float(cur.risk_probability),
            "predicted_label": int(cur.predicted_label),
            "threshold": float(cur.threshold),
            "above_threshold": bool(cur.risk_probability >= cur.threshold),
        },
        "explanation_available": has_shap,
        "report_available": has_report,
    }


def start_replay(db: Session, user_id: int, patient_id: int, speed: float) -> dict:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(404, "Patient not found")
    mv = _active_model(db)
    first = db.scalar(select(Prediction).where(*_conds(patient_id, mv.id))
                      .order_by(Prediction.prediction_hour).limit(1))
    if first is None:
        raise HTTPException(409, "No historical predictions are stored for this patient.")

    db.execute(update(ReplaySession)
               .where(ReplaySession.user_id == user_id, ReplaySession.patient_id == patient_id,
                      ReplaySession.status.in_(ACTIVE_STATUSES))
               .values(status="stopped", ended_at=func.now()))

    s = ReplaySession(user_id=user_id, patient_id=patient_id, speed=speed,
                      current_hour=first.prediction_hour, status="running")
    db.add(s)
    db.flush()
    _event(db, s, "start", {"speed": speed})
    _event(db, s, "advance", _pred_payload(first))
    db.add(AuditLog(user_id=user_id, action="replay_start", entity_type="patient",
                    entity_id=patient_id, details={"session_id": s.id}))
    _complete_if_last(db, s, mv.id)
    db.commit()
    return build_state(db, s)


def get_state(db: Session, user_id: int, session_id: int) -> dict:
    return build_state(db, _get_session(db, session_id, user_id))


def set_status(db: Session, user_id: int, session_id: int, new_status: str) -> dict:
    s = _get_session(db, session_id, user_id, lock=True)
    if s.status in ("completed", "stopped"):
        raise HTTPException(409, f"Replay is {s.status}; use previous or start a new replay.")
    if s.status != new_status:
        s.status = new_status
        _event(db, s, "pause" if new_status == "paused" else "resume")
    db.commit()
    return build_state(db, s)


def advance(db: Session, user_id: int, session_id: int) -> dict:
    s = _get_session(db, session_id, user_id, lock=True)
    if s.status == "stopped":
        raise HTTPException(409, "This replay session was stopped. Start a new one.")
    if s.status != "completed":
        mv = _active_model(db)
        nxt = db.scalar(select(Prediction)
                        .where(*_conds(s.patient_id, mv.id), Prediction.prediction_hour > s.current_hour)
                        .order_by(Prediction.prediction_hour).limit(1))
        if nxt is not None:
            s.current_hour = nxt.prediction_hour
            _event(db, s, "advance", _pred_payload(nxt))
        _complete_if_last(db, s, mv.id)
    db.commit()
    return build_state(db, s)


def step_back(db: Session, user_id: int, session_id: int) -> dict:
    s = _get_session(db, session_id, user_id, lock=True)
    if s.status == "stopped":
        raise HTTPException(409, "This replay session was stopped. Start a new one.")
    mv = _active_model(db)
    prev = db.scalar(select(Prediction)
                     .where(*_conds(s.patient_id, mv.id), Prediction.prediction_hour < s.current_hour)
                     .order_by(Prediction.prediction_hour.desc()).limit(1))
    if prev is not None:
        s.current_hour = prev.prediction_hour
        if s.status == "completed":
            s.status = "paused"
            s.ended_at = None
        _event(db, s, "previous", _pred_payload(prev))
    db.commit()
    return build_state(db, s)


def history(db: Session, user_id: int, session_id: int) -> dict:
    s = _get_session(db, session_id, user_id)
    mv = _active_model(db)
    rows = db.execute(
        select(Prediction.prediction_hour, Prediction.risk_probability,
               Prediction.predicted_label, Prediction.threshold)
        .where(*_conds(s.patient_id, mv.id), Prediction.prediction_hour <= s.current_hour)
        .order_by(Prediction.prediction_hour)).all()
    return {
        "session_id": s.id,
        "current_hour": s.current_hour,
        "threshold": float(mv.threshold),
        "points": [{"prediction_hour": r.prediction_hour,
                    "risk_probability": float(r.risk_probability),
                    "predicted_label": int(r.predicted_label)} for r in rows],
    }