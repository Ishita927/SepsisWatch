# from fastapi import APIRouter, Depends, HTTPException, Query
# from sqlalchemy import func, select
# from sqlalchemy.orm import Session

# from app.database import get_db
# from app.models import Patient, Prediction, ShapExplanation

# router = APIRouter(prefix="/api/v1/patients", tags=["patients"])


# @router.get("")
# def list_patients(search: str | None = None, limit: int = Query(50, le=200),
#                   offset: int = 0, db: Session = Depends(get_db)):
#     stmt = (
#         select(Patient.id, Patient.patient_code, Patient.source, Patient.age, Patient.gender,
#                func.count(Prediction.id).label("n_predictions"),
#                func.min(Prediction.prediction_hour).label("first_hour"),
#                func.max(Prediction.prediction_hour).label("last_hour"),
#                func.max(Prediction.risk_probability).label("max_risk"))
#         .outerjoin(Prediction, Prediction.patient_id == Patient.id)
#         .group_by(Patient.id).order_by(Patient.id).limit(limit).offset(offset)
#     )
#     if search:
#         stmt = stmt.where(Patient.patient_code.ilike(f"%{search}%"))
#     return [dict(r._mapping) for r in db.execute(stmt)]


# @router.get("/with-explanations")
# def patients_with_explanations(db: Session = Depends(get_db)):
#     """Patients/hours for which a detailed SHAP explanation is stored."""
#     stmt = (
#         select(Patient.id, Patient.patient_code, Prediction.prediction_hour)
#         .join(Prediction, Prediction.patient_id == Patient.id)
#         .join(ShapExplanation, ShapExplanation.prediction_id == Prediction.id)
#         .distinct().order_by(Patient.id, Prediction.prediction_hour)
#     )
#     return [{"patient_id": r.id, "patient_code": r.patient_code,
#              "prediction_hour": r.prediction_hour} for r in db.execute(stmt)]


# @router.get("/{patient_id}/predictions")
# def patient_predictions(patient_id: int, db: Session = Depends(get_db)):
#     if db.get(Patient, patient_id) is None:
#         raise HTTPException(404, "Patient not found")
#     rows = db.execute(
#         select(Prediction.id, Prediction.prediction_hour, Prediction.risk_probability,
#                Prediction.predicted_label, Prediction.threshold)
#         .where(Prediction.patient_id == patient_id).order_by(Prediction.prediction_hour)
#     )
#     return [dict(r._mapping) for r in rows]


# @router.get("/{patient_id}/predictions/{hour}/explanation")
# def stored_explanation(patient_id: int, hour: int, db: Session = Depends(get_db)):
#     pred = db.scalar(select(Prediction).where(
#         Prediction.patient_id == patient_id, Prediction.prediction_hour == hour))
#     if pred is None:
#         raise HTTPException(404, "Prediction not found")

#     feats = db.scalars(
#         select(ShapExplanation).where(ShapExplanation.prediction_id == pred.id)
#         .order_by(ShapExplanation.absolute_shap_value.desc())
#     ).all()
#     if not feats:
#         raise HTTPException(
#             404, "Detailed SHAP explanation has not been calculated for this prediction.")

#     return {
#         "prediction_id": pred.id, "prediction_hour": hour,
#         "probability": pred.risk_probability, "threshold": pred.threshold,
#         "predicted_label": pred.predicted_label,
#         "aggregation_method": feats[0].aggregation_method,
#         "features": [
#             {"rank": i, "feature": f.feature_name, "group": f.feature_group,
#              "shap_value": f.shap_value, "absolute_shap_value": f.absolute_shap_value,
#              "direction": f.direction, "hourly_values": f.hourly_values}
#             for i, f in enumerate(feats, start=1)
#         ],
#     }

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth_deps import require_roles
from app.database import get_db
from app.models import Patient
from app.schemas.patient_schema import PatientCreate, PatientUpdate, PatientOut, PatientList

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])
can_edit = require_roles("doctor", "admin")


@router.get("", response_model=PatientList)
def list_patients(search: str | None = None, skip: int = 0,
                  limit: int = Query(50, le=200), db: Session = Depends(get_db)):
    q = db.query(Patient)
    if search:
        q = q.filter(Patient.patient_code.ilike(f"%{search}%"))
    total = q.count()
    items = q.order_by(Patient.id).offset(skip).limit(limit).all()
    return {"total": total, "items": items}


@router.post("", response_model=PatientOut, status_code=201)
def add_patient(body: PatientCreate, db: Session = Depends(get_db), _=Depends(can_edit)):
    if db.query(Patient).filter(Patient.patient_code == body.patient_code).first():
        raise HTTPException(status_code=409, detail="Patient code already exists")
    patient = Patient(**body.model_dump())
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: int, body: PatientUpdate,
                   db: Session = Depends(get_db), _=Depends(can_edit)):
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(patient, field, value)
    db.commit()
    db.refresh(patient)
    return patient