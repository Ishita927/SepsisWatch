"""Run from backend/:  python -m scripts.import_shap
Safe to re-run: existing rows are skipped. Run import_predictions first."""
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.config import settings
from app.database import SessionLocal
from app.ml.feature_config import ALL_FEATURES, DYNAMIC_FEATURES, FEATURE_GROUPS, STATIC_FEATURES
from app.models import Patient, Prediction, ShapExplanation

AGGREGATION_METHOD = "sum_over_24h_signed"


def find_col(df, *names):
    lower = {c.lower(): c for c in df.columns}
    for n in names:
        if n.lower() in lower:
            return lower[n.lower()]
    return None


def main():
    summary = pd.read_csv(settings.ml_artifacts_dir / "patient_level_shap_summary.csv")
    print("CSV columns:", list(summary.columns), "| rows:", len(summary))

    c_pid = find_col(summary, "Patient_ID", "patient_id")
    c_hour = find_col(summary, "Prediction_Hour", "prediction_hour")
    c_feat = find_col(summary, "Feature", "feature_name")
    c_val = find_col(summary, "Aggregated_SHAP_Value", "shap_value", "SHAP_Value")
    if not all([c_pid, c_feat, c_val]):
        raise SystemExit("Could not find patient/feature/value columns. Paste the CSV columns printed above.")

    z = np.load(settings.ml_artifacts_dir / "test_patient_shap_values.npz")
    arrays = {}
    for i, (pid, hour) in enumerate(zip(z["patient_ids"], z["prediction_hours"])):
        dyn = z["dynamic_shap_values"][i]      # [24, 21]
        stat = z["static_shap_values"][i]      # [2]
        arrays[int(pid)] = {
            "hour": int(hour),
            "hourly": {f: dyn[:, j].astype(float).tolist() for j, f in enumerate(DYNAMIC_FEATURES)},
            "agg": {**{f: float(dyn[:, j].sum()) for j, f in enumerate(DYNAMIC_FEATURES)},
                    **{f: float(stat[k]) for k, f in enumerate(STATIC_FEATURES)}},
        }

    total_inserted, total_mismatch = 0, 0
    with SessionLocal() as db:
        for pid, grp in summary.groupby(c_pid):
            pid = int(pid)
            if pid not in arrays:
                print(f"WARNING: patient {pid} is in the CSV but not in the NPZ; skipped")
                continue
            info = arrays[pid]
            hour = int(grp[c_hour].iloc[0]) if c_hour else info["hour"]
            if hour != info["hour"]:
                print(f"WARNING: patient {pid}: CSV hour {hour} != NPZ hour {info['hour']}")

            pred_id = db.scalar(
                select(Prediction.id)
                .join(Patient, Patient.id == Prediction.patient_id)
                .where(Patient.dataset_patient_id == pid, Prediction.prediction_hour == hour)
                .order_by(Prediction.model_version_id.desc()).limit(1)
            )
            if pred_id is None:
                print(f"WARNING: no prediction row for patient {pid} hour {hour}; run import_predictions first")
                continue

            rows = []
            for _, r in grp.iterrows():
                f, v = str(r[c_feat]), float(r[c_val])
                if f not in ALL_FEATURES:
                    print(f"WARNING: unknown feature '{f}' skipped")
                    continue
                if abs(v - info["agg"][f]) > 1e-6:
                    total_mismatch += 1
                rows.append({
                    "prediction_id": pred_id, "feature_name": f,
                    "feature_group": FEATURE_GROUPS[f],
                    "shap_value": v, "absolute_shap_value": abs(v),
                    "direction": "positive" if v > 0 else "negative" if v < 0 else "neutral",
                    "aggregation_method": AGGREGATION_METHOD,
                    "hourly_values": info["hourly"].get(f),     # None for Age/Gender
                })

            res = db.execute(insert(ShapExplanation).values(rows)
                             .on_conflict_do_nothing(constraint="uq_shap_prediction_feature_method"))
            total_inserted += res.rowcount
            print(f"patient {pid} hour {hour}: {res.rowcount} new rows ({len(rows)} in CSV)")
        db.commit()

    print(f"\ninserted {total_inserted} rows | CSV-vs-NPZ mismatches: {total_mismatch}")


if __name__ == "__main__":
    main()