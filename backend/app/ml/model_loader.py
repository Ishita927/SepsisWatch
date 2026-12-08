from dataclasses import dataclass

import joblib
import torch

from app.config import settings
from app.ml.feature_config import PHYSIO_FEATURES, SCALING_FEATURES
from app.ml.model import SepsisLSTM_TrendAware


@dataclass
class ModelBundle:
    model: SepsisLSTM_TrendAware
    scaler: object
    medians: dict
    device: torch.device
    threshold: float
    model_version: str
    checkpoint_epoch: int
    checkpoint_val_pr_auc: float


def load_bundle() -> ModelBundle:
    """Load model + preprocessing artifacts once at API startup.

    SECURITY: joblib/pickle and torch.load(weights_only=False) can execute
    code on load. Only load these files from your own trusted artifacts.
    """
    art = settings.ml_artifacts_dir
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # weights_only=False is needed because the checkpoint also stores
    # optimizer state and a numpy float (pos_weight).
    ckpt = torch.load(art / settings.checkpoint_file, map_location=device, weights_only=False)

    model = SepsisLSTM_TrendAware()
    model.load_state_dict(ckpt["model_state_dict"], strict=True)
    model.to(device)
    model.eval()

    scaler = joblib.load(art / settings.scaler_file)
    medians_series = joblib.load(art / settings.medians_file)
    medians = {k: float(medians_series[k]) for k in PHYSIO_FEATURES}

    # ---- compatibility checks ----
    if scaler.n_features_in_ != len(SCALING_FEATURES):
        raise RuntimeError(f"Scaler expects {scaler.n_features_in_} features, "
                           f"config has {len(SCALING_FEATURES)}")
    if hasattr(scaler, "feature_names_in_") and list(scaler.feature_names_in_) != SCALING_FEATURES:
        raise RuntimeError(f"Scaler feature order mismatch: {list(scaler.feature_names_in_)}")

    return ModelBundle(
        model=model,
        scaler=scaler,
        medians=medians,
        device=device,
        threshold=settings.risk_threshold,
        model_version=settings.model_version,
        checkpoint_epoch=int(ckpt.get("epoch", -1)),
        checkpoint_val_pr_auc=float(ckpt.get("val_pr_auc", float("nan"))),
    )