"""Run from backend/:
    python -m scripts.import_historical
    python -m scripts.import_historical --dataset C:\\path\\to\\Dataset.csv
"""
import argparse

import pandas as pd
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from app.config import settings
from app.database import SessionLocal
from app.ml.shap_explainer import AGGREGATION_METHOD, load_saved_explanations
from app.models import ModelVersion, Observation, Patient, Prediction, ShapExplanation

CHUNK = 5000
OBS_COLUMNS = {
    "HR": "heart_rate", "O2Sat": "oxygen_saturation", "Temp": "temperature",
    "SBP": "systolic_bp", "MAP": "mean_arterial_pressure", "DBP": "diastolic_bp",
    "Resp": "respiratory_rate",
}


def chunks(rows):
    for i in range(0, len(rows), CHUNK):
        yield rows[i:i + CHUNK]


def clean(v):
    return None if pd.isna(v) else float(v)


def import_patients_and_predictions(db, mv):
    ref = pd.read_csv(settings.data_dir / "test_set_predictions.csv")
    ids = sorted(int(x) for x in ref.Patient_ID.unique())

    db.execute(
        insert(Patient).values([
            {"patient_code": f"H-{pid:05d}", "dataset_patient_id": pid, "source": "historical"}
            for pid in ids
        ]).on_conflict_do_nothing(index_elements=["dataset_patient_id"])
    )
    db.flush()
    pmap = dict(db.execute(
        select(Patient.dataset_patient_id, Patient.id).where(Patient.source == "historical")
    ).all())

    rows = [
        {
            "patient_id": pmap[int(r.Patient_ID)],
            "prediction_hour": int(r.Prediction_Hour),
            "risk_probability": float(r.Predicted_Probability),
            "predicted_label": int(r.Predicted_Label),
            "threshold": float(r.Threshold),
            "model_version_id": mv.id,
            "true_label": int(r.True_Label),
        }
        for r in ref.itertuples(index=False)
    ]
    for part in chunks(rows):
        db.execute(insert(Prediction).values(part)
                   .on_conflict_do_nothing(constraint="uq_prediction_patient_hour_model"))
    print(f"patients: {len(ids)}  predictions in CSV: {len(rows)}")
    return pmap


def import_observations(db, dataset_path, pmap):
    raw = pd.read_csv(dataset_path).dropna(subset=["Patient_ID"])
    raw["Patient_ID"] = raw["Patient_ID"].astype(int)
    raw = raw[raw["Patient_ID"].isin(pmap.keys())]

    demo = raw.sort_values(["Patient_ID", "Hour"]).groupby("Patient_ID").first()
    db.execute(update(Patient), [
        {"id": pmap[int(pid)], "age": clean(r.Age),
         "gender": None if pd.isna(r.Gender) else int(r.Gender)}
        for pid, r in demo.iterrows()
    ])

    rows = []
    for r in raw.itertuples(index=False):
        row = {"patient_id": pmap[int(r.Patient_ID)], "observation_hour": int(r.Hour)}
        for src, dst in OBS_COLUMNS.items():
            row[dst] = clean(getattr(r, src))
        rows.append(row)
    for part in chunks(rows):
        db.execute(insert(Observation).values(part)
                   .on_conflict_do_nothing(constraint="uq_observation_patient_hour"))
    print(f"observations imported: {len(rows)}")


def import_saved_shap(db, mv):
    for (pid, hour), exp in load_saved_explanations().items():
        pred_id = db.scalar(
            select(Prediction.id).join(Patient, Patient.id == Prediction.patient_id)
            .where(Patient.dataset_patient_id == pid,
                   Prediction.prediction_hour == hour,
                   Prediction.model_version_id == mv.id)
        )
        if pred_id is None:
            print(f"WARNING: no prediction row for patient {pid} hour {hour}")
            continue
        rows = [{
            "prediction_id": pred_id, "feature_name": f["feature"],
            "feature_group": f["group"], "shap_value": f["shap_value"],
            "absolute_shap_value": f["absolute_shap_value"], "direction": f["direction"],
            "aggregation_method": AGGREGATION_METHOD, "hourly_values": f["hourly_values"],
        } for f in exp["features"]]
        db.execute(insert(ShapExplanation).values(rows)
                   .on_conflict_do_nothing(constraint="uq_shap_prediction_feature_method"))
        print(f"SHAP saved: patient {pid} hour {hour} ({len(rows)} features)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", help="optional original Dataset.csv")
    args = ap.parse_args()

    with SessionLocal() as db:
        mv = db.scalar(select(ModelVersion).where(ModelVersion.version_name == settings.model_version))
        if mv is None:
            raise SystemExit("Run `python -m scripts.seed` first.")
        pmap = import_patients_and_predictions(db, mv)
        if args.dataset:
            import_observations(db, args.dataset, pmap)
        import_saved_shap(db, mv)
        db.commit()
    print("done")


if __name__ == "__main__":
    main()