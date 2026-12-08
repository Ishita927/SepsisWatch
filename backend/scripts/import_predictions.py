from pathlib import Path
import pandas as pd
from app.database import SessionLocal
from app.models import Patient, Prediction, ModelVersion

CSV = Path(__file__).resolve().parents[2] / "data" / "test_set_predictions.csv"

def pick(model, *names):
    for n in names:
        if hasattr(model, n):
            return n
    raise AttributeError(f"{model.__name__} has none of {names}")

# Patient / Prediction field names (auto-detected)
P_CODE   = pick(Patient, "patient_code", "code")
PR_PID   = pick(Prediction, "patient_id")
PR_HOUR  = pick(Prediction, "prediction_hour", "hour")
PR_PROB  = pick(Prediction, "risk_probability", "predicted_probability", "probability")
PR_LABEL = pick(Prediction, "predicted_label")
PR_MV    = pick(Prediction, "model_version_id")

df = pd.read_csv(CSV)
df["Patient_ID"] = df["Patient_ID"].astype(int)
df["Prediction_Hour"] = df["Prediction_Hour"].astype(int)
print(f"Read {len(df)} rows, {df['Patient_ID'].nunique()} patients")

db = SessionLocal()
try:
    mv = db.query(ModelVersion).first()
    if mv is None:
        raise SystemExit("No model version found. Run seed_model_version first.")

    if db.query(Prediction).filter(getattr(Prediction, PR_MV) == mv.id).count() > 0:
        raise SystemExit("Predictions already imported. Stopping to avoid duplicates.")

    # 1) patients
    existing = {c for (c,) in db.query(getattr(Patient, P_CODE)).all()}
    new_codes = [str(p) for p in sorted(df["Patient_ID"].unique()) if str(p) not in existing]
    db.bulk_insert_mappings(Patient, [{P_CODE: c} for c in new_codes])
    db.commit()
    print(f"Inserted {len(new_codes)} patients")

    code_to_id = {str(code): pid for code, pid in db.query(getattr(Patient, P_CODE), Patient.id).all()}

    # 2) predictions
    rows = []
    for r in df.itertuples(index=False):
        row = {
            PR_PID:   code_to_id[str(r.Patient_ID)],
            PR_HOUR:  int(r.Prediction_Hour),
            PR_PROB:  float(r.Predicted_Probability),
            PR_LABEL: int(r.Predicted_Label),
            PR_MV:    mv.id,
        }
        if hasattr(Prediction, "threshold"):
            row["threshold"] = float(r.Threshold)
        if hasattr(Prediction, "actual_label"):
            row["actual_label"] = int(r.True_Label)
        rows.append(row)

    for i in range(0, len(rows), 5000):
        db.bulk_insert_mappings(Prediction, rows[i:i + 5000])
        db.commit()
    print(f"Inserted {len(rows)} predictions")
finally:
    db.close()