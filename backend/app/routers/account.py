"""API for the Settings page. Prefix: /api/v1/account"""
import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.live import inference as inf
from app.live.auth import current_user, user_id
from app.live.intake import active_model, report_done, safe_count
from app.models import AIReport, AuditLog, Observation, Patient, Prediction, User

router = APIRouter(prefix="/api/v1/account", tags=["account"])

try:                                               # present once the AI report agent is installed
    from app.agent.settings import agent_settings
except Exception:                                  # pragma: no cover
    agent_settings = None


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


def _me(db: Session, user) -> User:
    me = db.get(User, user_id(user))
    if me is None:
        raise HTTPException(404, "User not found.")
    return me


@router.get("/overview")
def overview(db: Session = Depends(get_db), user=Depends(current_user)):
    me = _me(db, user)
    mv = active_model(db)
    count = lambda m, *w: safe_count(db, select(func.count()).select_from(m).where(*w))
    files = {"model checkpoint": inf.CHECKPOINT, "scaler": inf.SCALER_FILE, "training medians": inf.MEDIANS_FILE}
    return {
        "user": {"id": me.id, "email": me.email, "full_name": me.full_name, "role": me.role},
        "model": {"version": mv.version_name, "threshold": float(mv.threshold),
                  "lookback_hours": getattr(mv, "lookback_hours", inf.LOOKBACK),
                  "files": {k: (inf.ARTIFACTS / v).exists() for k, v in files.items()}},
        "ai": {"gemini_configured": bool(agent_settings and agent_settings.gemini_api_key),
               "gemini_model": agent_settings.gemini_model if agent_settings else "not installed",
               "reports_completed": count(AIReport, report_done())},
        "data": {"patients_total": count(Patient), "patients_live": count(Patient, Patient.source == "live"),
                 "predictions": count(Prediction), "observation_rows": count(Observation)},
    }


@router.patch("/profile")
def update_profile(body: ProfileUpdate, db: Session = Depends(get_db), user=Depends(current_user)):
    me = _me(db, user)
    me.full_name = body.full_name.strip()
    db.add(AuditLog(user_id=me.id, action="update_profile", entity_type="user", entity_id=me.id, details=None))
    db.commit()
    return {"full_name": me.full_name}


@router.post("/change-password")
def change_password(body: PasswordChange, db: Session = Depends(get_db), user=Depends(current_user)):
    me = _me(db, user)
    stored = (me.hashed_password or "")
    if not stored.startswith("$2"):
        raise HTTPException(400, "This account uses a password format this page cannot change.")
    if not bcrypt.checkpw(body.current_password.encode()[:72], stored.encode()):
        raise HTTPException(400, "The current password is not correct.")
    if body.current_password == body.new_password:
        raise HTTPException(422, "The new password must be different from the current one.")
    me.hashed_password = bcrypt.hashpw(body.new_password.encode()[:72], bcrypt.gensalt()).decode()
    db.add(AuditLog(user_id=me.id, action="change_password", entity_type="user", entity_id=me.id, details=None))
    db.commit()
    return {"changed": True}