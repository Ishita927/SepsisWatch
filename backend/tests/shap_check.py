"""Run from backend/:  python -m tests.shap_check"""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from app.config import settings
from app.ml.feature_config import ALL_FEATURES
from app.ml.model_loader import load_bundle
from app.ml.shap_explainer import ShapService

bundle = load_bundle()
svc = ShapService(bundle)
print(f"base value (mean background probability): {svc.base_value:.5f}")

ex = np.load(settings.ml_artifacts_dir / "separate_test_explainability.npz")
saved = np.load(settings.ml_artifacts_dir / "test_patient_shap_values.npz")
ref = pd.read_csv(settings.data_dir / "test_set_predictions.csv")

dyn, stat, probs = svc.explain(ex["dynamic"], ex["static"])

for i, (pid, hr) in enumerate(zip(ex["patient_ids"], ex["prediction_hours"])):
    csv_p = float(ref[(ref.Patient_ID == pid) & (ref.Prediction_Hour == hr)]
                  .Predicted_Probability.iloc[0])
    new = np.concatenate([dyn[i].sum(0), stat[i]])
    old = np.concatenate([saved["dynamic_shap_values"][i].sum(0), saved["static_shap_values"][i]])
    rho = spearmanr(new, old).statistic
    top_new = set(np.argsort(-np.abs(new))[:5])
    top_old = set(np.argsort(-np.abs(old))[:5])
    print(f"\npatient {pid:.0f} hour {hr}")
    print(f"  prob wrapper={probs[i]:.6f} csv={csv_p:.6f}  diff={abs(probs[i]-csv_p):.2e}")
    print(f"  Spearman(new vs saved) = {rho:.3f}")
    print(f"  top-5 overlap = {len(top_new & top_old)}/5")
    print(f"  top-3 new : {[ALL_FEATURES[k] for k in np.argsort(-np.abs(new))[:3]]}")
    print(f"  top-3 old : {[ALL_FEATURES[k] for k in np.argsort(-np.abs(old))[:3]]}")
    print(f"  additivity: sum(SHAP)={new.sum():+.4f}  prob-base={probs[i]-svc.base_value:+.4f}")