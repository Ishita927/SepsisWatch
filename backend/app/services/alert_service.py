from app.agent.tools import PRED_PROB
from app.models import Alert, ModelVersion, Prediction

ESCALATION_STEP = 0.05  # update an open alert only if risk rose by at least this much


def get_active_threshold(db) -> float:
    mv = (db.query(ModelVersion).filter(ModelVersion.is_active.is_(True))
            .order_by(ModelVersion.id.desc()).first())
    return float(mv.threshold) if mv else 0.33


def evaluate_prediction(db, prediction) -> dict:
    """Apply the alert policy. Returns {"action": "created"|"updated"|"none", "alert": Alert|None}."""
    prob = float(getattr(prediction, PRED_PROB.key))
    threshold = get_active_threshold(db)
    if prob < threshold:
        return {"action": "none", "alert": None}

    message = (f"Model risk {prob:.2f} is at or above the {threshold:.2f} threshold. "
               "Research model: clinician review required, this is not a diagnosis.")

    open_alert = (db.query(Alert)
                    .filter(Alert.patient_id == prediction.patient_id, Alert.status == "open")
                    .order_by(Alert.id.desc()).first())

    if open_alert is None:
        alert = Alert(patient_id=prediction.patient_id, prediction_id=prediction.id,
                      alert_type="high_risk", message=message, status="open")
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return {"action": "created", "alert": alert}

    previous = db.get(Prediction, open_alert.prediction_id) if open_alert.prediction_id else None
    prev_prob = float(getattr(previous, PRED_PROB.key)) if previous else 0.0
    if prob >= prev_prob + ESCALATION_STEP:
        open_alert.prediction_id = prediction.id
        open_alert.message = message
        open_alert.alert_type = "high_risk_escalated"
        db.commit()
        db.refresh(open_alert)
        return {"action": "updated", "alert": open_alert}

    return {"action": "none", "alert": open_alert}


# Backward-compatible name from Phase 7
def create_alert_if_needed(db, prediction):
    result = evaluate_prediction(db, prediction)
    return result["alert"] if result["action"] in ("created", "updated") else None