import numpy as np
import torch

from app.ml.model_loader import ModelBundle


@torch.no_grad()
def predict_probabilities(bundle: ModelBundle, dynamic: np.ndarray, static: np.ndarray) -> np.ndarray:
    """dynamic [N,24,21], static [N,2] (already preprocessed) -> probabilities [N]."""
    bundle.model.eval()
    dyn = torch.as_tensor(dynamic, dtype=torch.float32, device=bundle.device)
    stat = torch.as_tensor(static, dtype=torch.float32, device=bundle.device)
    logits = bundle.model(dyn, stat)
    return torch.sigmoid(logits).cpu().numpy().reshape(-1)


def predict_sepsis(bundle: ModelBundle, dynamic: np.ndarray, static: np.ndarray) -> list[dict]:
    probs = predict_probabilities(bundle, dynamic, static)
    return [
        {
            "risk_probability": float(p),
            "predicted_label": int(p >= bundle.threshold),
            "threshold": bundle.threshold,
            "model_version": bundle.model_version,
        }
        for p in probs
    ]