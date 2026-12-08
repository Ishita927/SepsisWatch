from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_deps import require_roles
from app.database import get_db
from app.models import Observation, Patient
from app.schemas.observation_schema import ObservationCreate, ObservationOut

router = APIRouter(prefix="/api/v1", tags=["observations"])


@router.post("/observations", response_model=ObservationOut, status_code=201)
def add_observation(body: ObservationCreate, db: Session = Depends(get_db),
                    _=Depends(require_roles("doctor", "admin"))):
    if db.get(Patient, body.patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    obs = Observation(**body.model_dump())
    db.add(obs)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409,
                            detail="An observation for this patient and hour already exists")
    db.refresh(obs)
    return obs


@router.get("/patients/{patient_id}/observations", response_model=list[ObservationOut])
def get_observations(patient_id: int, from_hour: int | None = None,
                     limit: int = Query(100, le=500), db: Session = Depends(get_db)):
    q = db.query(Observation).filter(Observation.patient_id == patient_id)
    if from_hour is not None:
        q = q.filter(Observation.observation_hour >= from_hour)
    return q.order_by(Observation.observation_hour).limit(limit).all()