import copy
import threading

import numpy as np
import pandas as pd
import shap
import torch
import torch.nn as nn

from app.config import settings
from app.ml.feature_config import (
    ALL_FEATURES, DYNAMIC_FEATURES, FEATURE_GROUPS, LOOKBACK, N_DYNAMIC,
)
from app.ml.model_loader import ModelBundle

N_DYN_FLAT = LOOKBACK * N_DYNAMIC            # 504
AGGREGATION_METHOD = "sum_over_24h_signed"   # matches your notebook's CSV

INTERPRETATION_NOTE = (
    "SHAP values show how much each input pushed this model's output up (positive) "
    "or down (negative) relative to the background data. They describe the model's "
    "behaviour, not clinical cause."
)


class SHAPModelWrapper(nn.Module):
    """Same wrapper as the notebook: flat 506-vector in, sigmoid probability out."""

    def __init__(self, original_model):
        super().__init__()
        self.original_model = original_model

    def forward(self, combined_input):
        dynamic_flat = combined_input[:, :N_DYN_FLAT]
        static_input = combined_input[:, N_DYN_FLAT:]
        dynamic_input = dynamic_flat.reshape(-1, LOOKBACK, N_DYNAMIC)
        logits = self.original_model(dynamic_input, static_input)
        return torch.sigmoid(logits).unsqueeze(1)


def combine(dynamic: np.ndarray, static: np.ndarray) -> np.ndarray:
    return np.concatenate([dynamic.reshape(len(dynamic), -1), static], axis=1).astype(np.float32)


class ShapService:
    def __init__(self, bundle: ModelBundle, nsamples: int = 200, seed: int = 42):
        self.nsamples = nsamples
        self.seed = seed
        self._lock = threading.Lock()      # GradientExplainer is not thread-safe

        # CPU copy: cuDNN LSTMs cannot backpropagate in eval mode on GPU.
        self.device = torch.device("cpu")
        model_cpu = copy.deepcopy(bundle.model).to(self.device).eval()
        self.wrapper = SHAPModelWrapper(model_cpu).to(self.device).eval()

        bg = np.load(settings.ml_artifacts_dir / "shap_background_dataset.npz")
        self.background = torch.tensor(
            combine(bg["dynamic"], bg["static"]), dtype=torch.float32, device=self.device
        )
        self.explainer = shap.GradientExplainer(self.wrapper, self.background)

        with torch.no_grad():
            self.base_value = float(self.wrapper(self.background).mean())

    def explain(self, dynamic: np.ndarray, static: np.ndarray):
        """dynamic [N,24,21], static [N,2] -> (dyn_shap [N,24,21], stat_shap [N,2], probs [N])."""
        x = torch.tensor(combine(dynamic, static), dtype=torch.float32, device=self.device)
        with self._lock:
            np.random.seed(self.seed)
            torch.manual_seed(self.seed)
            sv = self.explainer.shap_values(x, nsamples=self.nsamples)

        if isinstance(sv, list):
            sv = sv[0]
        sv = np.asarray(sv)
        if sv.ndim == 3 and sv.shape[-1] == 1:
            sv = sv[..., 0]

        dyn = sv[:, :N_DYN_FLAT].reshape(-1, LOOKBACK, N_DYNAMIC)
        stat = sv[:, N_DYN_FLAT:]
        with torch.no_grad():
            probs = self.wrapper(x).squeeze(1).cpu().numpy()
        return dyn, stat, probs


def summarize(dyn_shap, stat_shap, patient_id, prediction_hour,
              probability=None, base_value=None, source="computed") -> dict:
    """dyn_shap [24,21], stat_shap [2] -> structured, UI-ready explanation."""
    aggregated = np.concatenate([dyn_shap.sum(axis=0), stat_shap])      # 23 values
    features = []
    for j, name in enumerate(ALL_FEATURES):
        v = float(aggregated[j])
        features.append({
            "feature": name,
            "group": FEATURE_GROUPS[name],
            "shap_value": v,
            "absolute_shap_value": abs(v),
            "direction": "positive" if v > 0 else "negative" if v < 0 else "neutral",
            "hourly_values": dyn_shap[:, j].astype(float).tolist() if j < N_DYNAMIC else None,
        })
    features.sort(key=lambda f: f["absolute_shap_value"], reverse=True)
    for rank, f in enumerate(features, start=1):
        f["rank"] = rank

    hours = list(range(int(prediction_hour) - LOOKBACK + 1, int(prediction_hour) + 1))
    return {
        "patient_id": str(patient_id),
        "prediction_hour": int(prediction_hour),
        "source": source,
        "aggregation_method": AGGREGATION_METHOD,
        "probability": probability,
        "base_value": base_value,
        "shap_sum": float(aggregated.sum()),
        "features": features,
        "temporal": {
            "features": DYNAMIC_FEATURES,
            "hours": hours,
            "values": dyn_shap.astype(float).tolist(),   # [24][21]
        },
        "interpretation_note": INTERPRETATION_NOTE,
    }


def load_saved_explanations() -> dict:
    """Import your 3 notebook explanations. Keyed by (patient_id:int, hour:int)."""
    z = np.load(settings.ml_artifacts_dir / "test_patient_shap_values.npz")
    ref = pd.read_csv(settings.data_dir / "test_set_predictions.csv")

    out = {}
    for i, (pid, hour) in enumerate(zip(z["patient_ids"], z["prediction_hours"])):
        pid, hour = int(pid), int(hour)
        row = ref[(ref.Patient_ID == pid) & (ref.Prediction_Hour == hour)]
        exp = summarize(
            z["dynamic_shap_values"][i], z["static_shap_values"][i],
            patient_id=pid, prediction_hour=hour,
            probability=float(row.Predicted_Probability.iloc[0]) if len(row) else None,
            source="saved_notebook_shap",
        )
        exp["true_label"] = int(z["true_labels"][i])
        if len(row):
            exp["predicted_label"] = int(row.Predicted_Label.iloc[0])
            exp["threshold"] = float(row.Threshold.iloc[0])
        out[(pid, hour)] = exp
    return out