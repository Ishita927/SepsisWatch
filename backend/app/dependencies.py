from fastapi import HTTPException, Request
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User


def get_current_user_stub(db: Session = Depends(get_db)) -> User:
    """TEMPORARY until the auth phase: returns the seeded admin user."""
    user = db.scalar(select(User).where(User.role == "admin", User.is_active.is_(True))
                     .order_by(User.id).limit(1))
    if user is None:
        raise HTTPException(status_code=503, detail="No user found. Run: python -m scripts.seed")
    return user


def get_bundle(request: Request):
    return request.app.state.ml


def get_shap(request: Request):
    svc = getattr(request.app.state, "shap", None)
    if svc is None:
        raise HTTPException(status_code=503, detail="SHAP engine is not available")
    return svc


def get_saved_shap(request: Request) -> dict:
    return getattr(request.app.state, "saved_shap", {})