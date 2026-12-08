"""Adding a NEW (live) patient: profile -> hourly observations -> model predictions -> alert."""
import re
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.live import inference as inf
from app.models import AIReport, Alert, AuditLog, ModelVersion, Observation, Patient, Prediction

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
MAX_HOUR = 5000
# Typo guards (not clinical normal ranges): values outside these are almost certainly entry mistakes.
LIMITS = {"HR": (10, 300), "O2Sat": (30, 100), "Temp": (25, 45), "SBP": (20, 300),
          "MAP": (10, 250), "DBP": (5, 250), "Resp": (1, 80)}
ALERT_TYPE = "model_risk_above_threshold"


def active_model(db: Session) -> ModelVersion:
    mv = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True))
                   .order_by(ModelVersion.id.desc()).limit(1))
    if mv is None:
        raise HTTPException(503, "No active model version in the database.")
    return mv


def get_live_patient(db: Session, patient_id: int) -> Patient:
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(404, "Patient not found.")
    if p.source != "live":
        raise HTTPException(403, "Research (historical) patients are read-only. "
                                 "Only patients added here can receive new observations or predictions.")
    return p


def report_done():
    """'Completed report' filter; tolerates a model that has no status column yet."""
    return AIReport.status == "completed" if hasattr(AIReport, "status") else true()


def safe_count(db: Session, stmt) -> int:
    """Count that never breaks a page if an optional table/column is missing (e.g. a migration not run yet)."""
    try:
        return db.scalar(stmt) or 0
    except Exception:
        db.rollback()
        return 0


def _audit(db, user_id, action, entity_id, details):
    db.add(AuditLog(user_id=user_id, action=action, entity_type="patient", entity_id=entity_id, details=details))


def create_patient(db: Session, user_id, *, patient_code, age, gender, icu_unit, icu_admission_time) -> Patient:
    if patient_code:
        code = patient_code.strip()
        if not CODE_RE.match(code):
            raise HTTPException(422, "Patient code must be 3-32 characters: letters, digits, '-' or '_'.")
        if db.scalar(select(Patient.id).where(Patient.patient_code == code)):
            raise HTTPException(409, f"Patient code {code} already exists.")
    else:
        n = db.scalar(select(func.count()).select_from(Patient).where(Patient.source == "live")) or 0
        while True:
            n += 1
            code = f"L-{n:05d}"
            if not db.scalar(select(Patient.id).where(Patient.patient_code == code)):
                break
    p = Patient(patient_code=code, age=float(age), gender=int(gender), icu_unit=(icu_unit or None),
                icu_admission_time=icu_admission_time, source="live")
    db.add(p)
    db.flush()
    _audit(db, user_id, "create_patient", p.id, {"patient_code": code})
    db.commit()
    db.refresh(p)
    return p


def validate_rows(rows: list[dict]) -> list[dict]:
    errors, seen = [], set()
    for i, r in enumerate(rows, start=1):
        h = r.get("hour")
        if not isinstance(h, int) or h < 0 or h > MAX_HOUR:
            errors.append({"row": i, "hour": h, "error": f"hour must be a whole number from 0 to {MAX_HOUR}"})
            continue
        if h in seen:
            errors.append({"row": i, "hour": h, "error": "this hour appears twice in the data you sent"})
        seen.add(h)
        for name, (lo, hi) in LIMITS.items():
            v = r.get(name)
            if v is not None and not (lo <= v <= hi):
                errors.append({"row": i, "hour": h, "error": f"{name} = {v} is outside {lo}-{hi}; check for a typing mistake"})
    return errors


def add_observations(db: Session, user_id, patient_id: int, rows: list[dict]) -> dict:
    p = get_live_patient(db, patient_id)
    errors = validate_rows(rows)
    if errors:
        raise HTTPException(422, {"message": "Some rows are invalid. Nothing was saved.", "errors": errors[:30]})
    have = set(db.scalars(select(Observation.observation_hour).where(Observation.patient_id == p.id)).all())
    dup = sorted(r["hour"] for r in rows if r["hour"] in have)
    if dup:
        raise HTTPException(409, {"message": "These hours are already recorded. Recorded observations cannot be "
                                             "changed because predictions may already depend on them. "
                                             "Nothing was saved.", "errors": [{"hour": h} for h in dup[:30]]})
    for r in rows:
        db.add(Observation(patient_id=p.id, observation_hour=r["hour"],
                           **{col: r.get(k) for k, col in inf.VITAL_COLUMNS.items()}))
    _audit(db, user_id, "add_observations", p.id, {"rows": len(rows)})
    db.commit()
    hrs = list(have) + [r["hour"] for r in rows]
    return {"inserted": len(rows), "total_observations": len(hrs), "first_hour": min(hrs), "last_hour": max(hrs)}


def run_predictions(db: Session, user_id, patient_id: int, predictor=None) -> dict:
    p = get_live_patient(db, patient_id)
    mv = active_model(db)
    try:
        raw = inf.observations_frame(db, p)
    except inf.InputUnavailable as e:
        raise HTTPException(422, str(e))
    n_obs = len(raw)

    existing = set(db.scalars(select(Prediction.prediction_hour).where(
        Prediction.patient_id == p.id, Prediction.model_version_id == mv.id)).all())

    predictor = predictor or _get_predictor()
    processed = inf.preprocess(raw, predictor.scaler, predictor.medians)
    windows = inf.all_windows(processed)
    todo = [w for w in windows if w[1] not in existing]
    if not windows:
        return {"patient_id": p.id, "new_predictions": 0, "total_predictions": len(existing),
                "observations": n_obs, "latest": _latest(db, p.id, mv),
                "message": (f"{n_obs} hourly record(s) stored. The model needs {inf.LOOKBACK} consecutive "
                            "hours (for example hours 0-23) before it can make its first prediction. "
                            "A missing hour breaks the window.")}
    new_ids = []
    if todo:
        probs = predictor.predict(np_stack([w[2] for w in todo]), np_stack([w[3] for w in todo]))
        thr = float(mv.threshold)
        rows = [Prediction(patient_id=p.id, prediction_hour=w[1], risk_probability=float(pr),
                           predicted_label=int(pr >= thr), threshold=thr, model_version_id=mv.id)
                for w, pr in zip(todo, probs)]
        try:
            db.add_all(rows)
            db.flush()
            new_ids = [r.id for r in rows]
            newest = max(rows, key=lambda r: r.prediction_hour)
            _maybe_alert(db, p, newest)
            _audit(db, user_id, "run_predictions", p.id, {"new": len(rows), "model": mv.version_name})
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Predictions for this patient were created by another request. Reload the page.")
    return {"patient_id": p.id, "new_predictions": len(new_ids), "total_predictions": len(existing) + len(new_ids),
            "observations": n_obs, "latest": _latest(db, p.id, mv),
            "message": (f"Created {len(new_ids)} new prediction(s)." if new_ids
                        else "All possible predictions already exist for the stored observations.")}


def np_stack(items):
    import numpy as np
    return np.stack(items).astype(np.float32)


def _get_predictor():
    try:
        return inf.get_predictor()
    except Exception as e:                                           # torch missing, bad checkpoint, ...
        raise HTTPException(503, f"The prediction model could not be loaded ({type(e).__name__}: {str(e)[:200]}). "
                                 "Check that torch is installed and ml_artifacts contains the model files.")


def _maybe_alert(db, patient: Patient, newest: Prediction):
    if newest.predicted_label != 1:
        return
    if db.scalar(select(Alert.id).where(Alert.patient_id == patient.id, Alert.status == "open",
                                        Alert.alert_type == ALERT_TYPE)):
        return
    db.add(Alert(patient_id=patient.id, prediction_id=newest.id, alert_type=ALERT_TYPE, status="open",
                 message=(f"Model risk {newest.risk_probability:.1%} at hour {newest.prediction_hour} is above the "
                          f"{newest.threshold:.0%} threshold. Research model output for clinical review; "
                          "not a diagnosis.")))


def _latest(db, patient_id, mv):
    r = db.execute(select(Prediction.id, Prediction.prediction_hour, Prediction.risk_probability,
                          Prediction.predicted_label, Prediction.threshold)
                   .where(Prediction.patient_id == patient_id, Prediction.model_version_id == mv.id)
                   .order_by(Prediction.prediction_hour.desc()).limit(1)).first()
    if r is None:
        return None
    return {"prediction_id": r.id, "hour": r.prediction_hour, "risk_probability": float(r.risk_probability),
            "threshold": float(r.threshold), "above_threshold": bool(r.risk_probability >= r.threshold)}