# from fastapi import APIRouter, Depends
# from pydantic import BaseModel, Field
# from sqlalchemy.orm import Session

# from app.database import get_db
# from app.dependencies import get_current_user_stub
# from app.replay import replay_service as svc

# router = APIRouter(prefix="/api/v1/replay", tags=["replay"])


# class ReplayStartRequest(BaseModel):
#     speed: float = Field(1.0, ge=0.25, le=10)


# @router.post("/start/{patient_id}")
# def start(patient_id: int, body: ReplayStartRequest | None = None,
#           db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     speed = body.speed if body else 1.0
#     return svc.start_replay(db, user.id, patient_id, speed)


# @router.post("/{session_id}/pause")
# def pause(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     return svc.set_status(db, user.id, session_id, "paused")


# @router.post("/{session_id}/resume")
# def resume(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     return svc.set_status(db, user.id, session_id, "running")


# @router.post("/{session_id}/next")
# def next_step(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     return svc.advance(db, user.id, session_id)


# @router.post("/{session_id}/previous")
# def previous_step(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     return svc.step_back(db, user.id, session_id)


# @router.get("/{session_id}/state")
# def state(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     return svc.get_state(db, user.id, session_id)


# @router.get("/{session_id}/history")
# def history(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user_stub)):
#     return svc.history(db, user.id, session_id)


from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agent.tools import PRED_HOUR, PRED_PROB
from app.auth_deps import get_current_user
from app.database import get_db
from app.models import Prediction
from app.models.replay import ReplaySession

router = APIRouter(prefix="/api/v1/replay", tags=["replay"])


def _state(db, s):
    preds = (db.query(Prediction).filter(Prediction.patient_id == s.patient_id)
               .order_by(PRED_HOUR).limit(s.current_step + 1).all())  # no future leakage
    history = [{"hour": getattr(p, PRED_HOUR.key),
                "probability": float(getattr(p, PRED_PROB.key))} for p in preds]
    cur = preds[-1]
    threshold = float(getattr(cur, "threshold", 0.33) or 0.33)
    return {"session_id": s.id, "patient_id": s.patient_id, "status": s.status,
            "current_step": s.current_step + 1, "total_steps": s.total_steps,
            "current": {**history[-1], "predicted_label": cur.predicted_label,
                        "threshold": threshold,
                        "alert": history[-1]["probability"] >= threshold},
            "history": history}


@router.post("/start/{patient_id}", status_code=201)
def start(patient_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    n = db.query(Prediction).filter(Prediction.patient_id == patient_id).count()
    if n == 0:
        raise HTTPException(status_code=404, detail="No predictions to replay for this patient")
    s = ReplaySession(patient_id=patient_id, user_id=user.id, current_step=0, total_steps=n)
    db.add(s); db.commit(); db.refresh(s)
    return {"session_id": s.id, "total_steps": n}


@router.get("/{session_id}/state")
def state(session_id: int, db: Session = Depends(get_db)):
    s = db.get(ReplaySession, session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Replay session not found")
    return _state(db, s)


@router.post("/{session_id}/next")
def next_step(session_id: int, db: Session = Depends(get_db)):
    s = db.get(ReplaySession, session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Replay session not found")
    if s.current_step + 1 < s.total_steps:
        s.current_step += 1
    if s.current_step + 1 >= s.total_steps:
        s.status = "completed"
    db.commit()
    return _state(db, s)