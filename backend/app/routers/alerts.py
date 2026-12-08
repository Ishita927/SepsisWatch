from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth_deps import get_current_user
from app.database import get_db
from app.models import Alert, Patient

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


def _out(a, code):
    return {"id": a.id, "patient_id": a.patient_id, "patient_code": code,
            "prediction_id": a.prediction_id, "alert_type": a.alert_type,
            "message": a.message, "status": a.status,
            "acknowledged_by": a.acknowledged_by,
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
            "created_at": a.created_at.isoformat() if a.created_at else None}


@router.get("")
def list_alerts(status: str | None = None, limit: int = Query(50, le=200),
                db: Session = Depends(get_db)):
    q = db.query(Alert, Patient.patient_code).join(Patient, Patient.id == Alert.patient_id)
    if status:
        q = q.filter(Alert.status == status)
    rows = q.order_by(Alert.created_at.desc()).limit(limit).all()
    return [_out(a, code) for a, code in rows]


@router.patch("/{alert_id}/acknowledge")
def acknowledge(alert_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    if alert.status != "acknowledged":
        alert.status = "acknowledged"
        alert.acknowledged_by = user.id
        alert.acknowledged_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(alert)
    code = db.get(Patient, alert.patient_id).patient_code
    return _out(alert, code)

@router.get("/count")
def alert_count(db: Session = Depends(get_db)):
    return {"open": db.query(Alert).filter(Alert.status == "open").count()}