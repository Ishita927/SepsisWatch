"""Server-driven historical replay over STORED predictions. Nothing is generated or interpolated.
The server owns the cursor (replay_sessions.current_hour); the browser only asks for the next step.
The actual outcome label is never returned, and history never goes beyond the current position."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.live.intake import active_model, report_done, safe_count
from app.models import (AIReport, AuditLog, Patient, Prediction, ReplayEvent, ReplaySession, ShapExplanation)

ACTIVE = ("running", "paused")
ACTIONS = ("pause", "resume", "next", "previous", "stop")


def _conds(patient_id, model_id):
    return (Prediction.patient_id == patient_id, Prediction.model_version_id == model_id)


def _session(db, sid, user_id, lock=False) -> ReplaySession:
    stmt = select(ReplaySession).where(ReplaySession.id == sid, ReplaySession.user_id == user_id)
    s = db.scalar(stmt.with_for_update() if lock else stmt)
    if s is None:
        raise HTTPException(404, "Replay session not found.")
    return s


def _event(db, s, kind, payload=None):
    db.add(ReplayEvent(session_id=s.id, event_hour=s.current_hour if s.current_hour is not None else 0,
                       event_type=kind, payload=payload))


def _finish_if_last(db, s, model_id):
    more = db.scalar(select(func.count()).select_from(Prediction)
                     .where(*_conds(s.patient_id, model_id), Prediction.prediction_hour > s.current_hour))
    if not more and s.status != "completed":
        s.status, s.ended_at = "completed", datetime.now(timezone.utc)
        _event(db, s, "complete")


def state(db: Session, s: ReplaySession) -> dict:
    mv = active_model(db)
    c = _conds(s.patient_id, mv.id)
    total = db.scalar(select(func.count()).select_from(Prediction).where(*c))
    pos = db.scalar(select(func.count()).select_from(Prediction).where(*c, Prediction.prediction_hour <= s.current_hour))
    first, last = db.execute(select(func.min(Prediction.prediction_hour), func.max(Prediction.prediction_hour)).where(*c)).one()
    cur = db.scalar(select(Prediction).where(*c, Prediction.prediction_hour == s.current_hour))
    pts = db.execute(select(Prediction.prediction_hour, Prediction.risk_probability, Prediction.predicted_label)
                     .where(*c, Prediction.prediction_hour <= s.current_hour)
                     .order_by(Prediction.prediction_hour)).all()
    cur_id, patient_id = cur.id, s.patient_id
    has_shap = safe_count(db, select(func.count()).select_from(ShapExplanation)
                          .where(ShapExplanation.prediction_id == cur_id)) > 0
    has_report = safe_count(db, select(func.count()).select_from(AIReport)
                            .where(AIReport.prediction_id == cur_id, report_done())) > 0
    pt = db.get(Patient, patient_id)
    return {
        "session_id": s.id, "patient_id": s.patient_id, "patient_code": pt.patient_code,
        "status": s.status, "speed": s.speed, "current_hour": s.current_hour,
        "position": pos, "total": total, "first_hour": first, "last_hour": last, "at_end": pos == total,
        "model_version": mv.version_name, "threshold": float(mv.threshold),
        "current": {"prediction_id": cur.id, "hour": cur.prediction_hour,
                    "risk_probability": float(cur.risk_probability), "predicted_label": int(cur.predicted_label),
                    "threshold": float(cur.threshold), "above_threshold": bool(cur.risk_probability >= cur.threshold)},
        "explanation_available": has_shap, "report_available": has_report,
        "points": [{"prediction_hour": r.prediction_hour, "risk_probability": float(r.risk_probability),
                    "predicted_label": int(r.predicted_label)} for r in pts],
    }


def start(db: Session, user_id, patient_id: int, speed: float) -> dict:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(404, "Patient not found.")
    mv = active_model(db)
    first = db.scalar(select(Prediction).where(*_conds(patient_id, mv.id)).order_by(Prediction.prediction_hour).limit(1))
    if first is None:
        raise HTTPException(409, "No stored predictions exist for this patient, so there is nothing to replay.")
    for old in db.scalars(select(ReplaySession).where(ReplaySession.user_id == user_id,
                                                      ReplaySession.patient_id == patient_id,
                                                      ReplaySession.status.in_(ACTIVE))):
        old.status, old.ended_at = "stopped", datetime.now(timezone.utc)
    s = ReplaySession(user_id=user_id, patient_id=patient_id, speed=speed,
                      current_hour=first.prediction_hour, status="running")
    db.add(s)
    db.flush()
    _event(db, s, "start", {"speed": speed})
    _event(db, s, "advance", {"risk_probability": float(first.risk_probability)})
    db.add(AuditLog(user_id=user_id, action="replay_start", entity_type="patient", entity_id=patient_id,
                    details={"session_id": s.id}))
    _finish_if_last(db, s, mv.id)
    db.commit()
    return state(db, s)


def get(db: Session, user_id, sid: int) -> dict:
    return state(db, _session(db, sid, user_id))


def act(db: Session, user_id, sid: int, action: str) -> dict:
    if action not in ACTIONS:
        raise HTTPException(404, f"Unknown replay action '{action}'.")
    s = _session(db, sid, user_id, lock=True)
    mv = active_model(db)
    if action == "stop":
        if s.status in ACTIVE:
            s.status, s.ended_at = "stopped", datetime.now(timezone.utc)
            _event(db, s, "stop")
    elif s.status == "stopped":
        raise HTTPException(409, "This replay was stopped. Start a new one.")
    elif action in ("pause", "resume"):
        if s.status == "completed":
            raise HTTPException(409, "The replay is complete. Use Previous or Restart.")
        want = "paused" if action == "pause" else "running"
        if s.status != want:
            s.status = want
            _event(db, s, action)
    elif action == "next":
        if s.status != "completed":
            nxt = db.scalar(select(Prediction).where(*_conds(s.patient_id, mv.id), Prediction.prediction_hour > s.current_hour)
                            .order_by(Prediction.prediction_hour).limit(1))
            if nxt is not None:
                s.current_hour = nxt.prediction_hour
                _event(db, s, "advance", {"risk_probability": float(nxt.risk_probability)})
            _finish_if_last(db, s, mv.id)
    elif action == "previous":
        prev = db.scalar(select(Prediction).where(*_conds(s.patient_id, mv.id), Prediction.prediction_hour < s.current_hour)
                         .order_by(Prediction.prediction_hour.desc()).limit(1))
        if prev is not None:
            s.current_hour = prev.prediction_hour
            if s.status == "completed":
                s.status, s.ended_at = "paused", None
            _event(db, s, "previous", {"risk_probability": float(prev.risk_probability)})
    db.commit()
    return state(db, s)