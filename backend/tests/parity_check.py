"""Run from backend/:
    python -m tests.parity_check                       # Check A only
    python -m tests.parity_check path/to/Dataset.csv   # Check A + Check B
"""
import sys

import numpy as np
import pandas as pd

from app.config import settings
from app.ml.inference import predict_probabilities
from app.ml.model_loader import load_bundle
from app.ml.preprocessing import build_windows, preprocess_history

TOL = 1e-5   # the saved CSV stores probabilities to ~6 decimals


def load_reference() -> pd.DataFrame:
    return pd.read_csv(settings.data_dir / "test_set_predictions.csv")


def check_a(bundle, ref):
    print("\n=== CHECK A: saved tensors -> model ===")
    z = np.load(settings.ml_artifacts_dir / "separate_test_explainability.npz")
    probs = predict_probabilities(bundle, z["dynamic"], z["static"])

    ok = True
    for pid, hr, p in zip(z["patient_ids"], z["prediction_hours"], probs):
        row = ref[(ref.Patient_ID == pid) & (ref.Prediction_Hour == hr)]
        if row.empty:
            print(f"patient {pid} hour {hr}: NOT FOUND in CSV"); ok = False; continue
        expected = float(row.Predicted_Probability.iloc[0])
        diff = abs(expected - float(p))
        label = int(p >= bundle.threshold)
        good = diff <= TOL and label == int(row.Predicted_Label.iloc[0])
        ok &= good
        print(f"patient {pid:.0f} hr {hr}: model={p:.6f} csv={expected:.6f} "
              f"diff={diff:.2e} label={label} -> {'PASS' if good else 'FAIL'}")
    print("CHECK A:", "PASS" if ok else "FAIL")


def check_b(bundle, ref, dataset_path):
    print("\n=== CHECK B: raw data -> full pipeline ===")
    raw = pd.read_csv(dataset_path)
    raw = raw.dropna(subset=["Patient_ID"])                  # as in notebook
    raw = raw[raw["Patient_ID"].isin(ref["Patient_ID"].unique())]

    processed = preprocess_history(raw, bundle)
    dyn, stat, meta = build_windows(processed)
    meta["probability"] = predict_probabilities(bundle, dyn, stat)

    merged = ref.merge(meta, on=["Patient_ID", "Prediction_Hour"], how="outer", indicator=True)
    print("rows only in CSV :", (merged._merge == "left_only").sum())
    print("rows only rebuilt:", (merged._merge == "right_only").sum())

    both = merged[merged._merge == "both"]
    diff = (both.Predicted_Probability - both.probability).abs()
    label_mismatch = ((both.probability >= bundle.threshold).astype(int)
                      != both.Predicted_Label).sum()
    print(f"compared rows    : {len(both)}")
    print(f"max |prob diff|  : {diff.max():.2e}")
    print(f"rows over {TOL}  : {(diff > TOL).sum()}")
    print(f"label mismatches : {label_mismatch}")
    print("CHECK B:", "PASS" if (diff.max() <= TOL and label_mismatch == 0
                                 and len(both) == len(ref)) else "FAIL")


if __name__ == "__main__":
    bundle = load_bundle()
    ref = load_reference()
    check_a(bundle, ref)
    if len(sys.argv) > 1:
        check_b(bundle, ref, sys.argv[1])