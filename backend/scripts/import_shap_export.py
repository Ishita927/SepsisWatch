import json
from pathlib import Path

from app.agent.tools import PRED_HOUR, PRED_PROB
from app.database import SessionLocal
from app.models import Observation, Patient, Prediction, ShapExplanation

FILE = Path(__file__).resolve().parents[2] / "data" / "shap_export.json"
data = json.loads(FILE.read_text(encoding="utf-8"))

VITAL_COLUMNS = {"HR": "heart_rate", "O2Sat": "oxygen_saturation", "Temp": "temperature",
                 "SBP": "systolic_bp", "MAP": "mean_arterial_pressure",
                 "DBP": "diastolic_bp", "Resp": "respiratory_rate"}


def shap_row(pred_id, feature, value, method, step=None):
    v = float(value)
    return ShapExplanation(prediction_id=pred_id, feature_name=feature, shap_value=v,
                           absolute_shap_value=abs(v), direction="positive" if v >= 0 else "negative",
                           aggregation_method=method, hour_step=step)


db = SessionLocal()
try:
    for item in data["patients"]:
        code, hour = str(item["patient_code"]), int(item["prediction_hour"])
        patient = db.query(Patient).filter(Patient.patient_code == code).first()
        if patient is None:
            print(f"SKIP {code}: patient not in the database")
            continue
        pred = (db.query(Prediction)
                  .filter(Prediction.patient_id == patient.id, PRED_HOUR == hour).first())
        if pred is None:
            print(f"SKIP {code}: no prediction at hour {hour}")
            continue
        db_prob = float(getattr(pred, PRED_PROB.key))
        if abs(db_prob - item["probability"]) > 1e-3:
            print(f"WARNING {code}: database probability {db_prob:.4f} differs from export {item['probability']:.4f}")

        # 1) SHAP rows: 504 hourly + 21 totals + 2 static (+1 baseline)
        db.query(ShapExplanation).filter(ShapExplanation.prediction_id == pred.id).delete()
        rows = []
        for feature, series in item["dynamic_by_hour"].items():
            for step, v in enumerate(series, start=1):          # step 24 = the prediction hour
                rows.append(shap_row(pred.id, feature, v, "per_hour", step))
            rows.append(shap_row(pred.id, feature, sum(series), "sum_24h"))
        for feature, v in item["static"].items():
            rows.append(shap_row(pred.id, feature, v, "static"))
        if data.get("baseline_probability") is not None:
            rows.append(shap_row(pred.id, "BASELINE_PROBABILITY", data["baseline_probability"], "baseline"))
        db.add_all(rows)

        # 2) Age and gender of the patient, if still empty
        if hasattr(Patient, "age") and patient.age is None and item.get("age") is not None:
            patient.age = int(item["age"])
        if hasattr(Patient, "gender") and patient.gender is None and item.get("gender") is not None:
            patient.gender = int(item["gender"])

        # 3) The 24 hours of measured vitals (unmeasured hours stay empty, nothing is invented)
        existing = {h for (h,) in db.query(Observation.observation_hour)
                                    .filter(Observation.patient_id == patient.id).all()}
        added = 0
        for t in range(24):
            h = hour - 23 + t
            values = {col: item["vitals_by_hour"][name][t] for name, col in VITAL_COLUMNS.items()}
            if h in existing or all(v is None for v in values.values()):
                continue
            obs = Observation(patient_id=patient.id, observation_hour=h)
            for col, v in values.items():
                if hasattr(Observation, col):
                    setattr(obs, col, v)
            db.add(obs)
            added += 1

        db.commit()
        print(f"OK patient {code} (database id {patient.id}) hour {hour}: {len(rows)} SHAP rows, {added} observation rows")
finally:
    db.close()