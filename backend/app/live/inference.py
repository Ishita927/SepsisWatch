"""Rebuild the LSTM input from stored hourly observations and run the model (notebook logic).

Notebook cell                       ->  here
 CELL-46 missingness flags               preprocess()   (flags BEFORE filling)
 CELL-47 ffill / medians / scaler        preprocess()   (saved medians + saved scaler, never refitted)
 CELL-56 delta features                  preprocess()   (differences of the SCALED values, first row = 0)
 CELL-57 24 consecutive hours            build_window() / all_windows()
Heavy libraries (torch) are imported lazily.
"""
import threading
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.models import Observation, Patient

ROOT = Path(__file__).resolve().parents[3]                     # .../SepsisWatch
ARTIFACTS = ROOT / "ml_artifacts"
CHECKPOINT = "best_sepsis_lstm_trend_aware_extra_layer.pt"
SCALER_FILE = "feature_scaler_with_missingness.pkl"
MEDIANS_FILE = "train_medians_with_missingness.pkl"

PHYSIO = ["HR", "O2Sat", "Temp", "SBP", "MAP", "DBP", "Resp"]
MISSING = [f + "_missing" for f in PHYSIO]
DELTA = [f + "_delta" for f in PHYSIO]
DYNAMIC = PHYSIO + MISSING + DELTA                              # 21, the order the LSTM was trained on
STATIC = ["Age", "Gender"]
SCALING = PHYSIO + ["Age"]                                      # the 8 features the scaler was fitted on
LOOKBACK = 24
VITAL_COLUMNS = {"HR": "heart_rate", "O2Sat": "oxygen_saturation", "Temp": "temperature",
                 "SBP": "systolic_bp", "MAP": "mean_arterial_pressure",
                 "DBP": "diastolic_bp", "Resp": "respiratory_rate"}


class InputUnavailable(Exception):
    """The model input cannot be rebuilt; the message explains why in plain words."""


def observations_frame(db, patient: Patient, upto_hour: int | None = None) -> pd.DataFrame:
    if patient.age is None or patient.gender is None:
        raise InputUnavailable("Age/gender are not stored for this patient.")
    cols = [getattr(Observation, c) for c in VITAL_COLUMNS.values()]
    stmt = select(Observation.observation_hour, *cols).where(Observation.patient_id == patient.id)
    if upto_hour is not None:
        stmt = stmt.where(Observation.observation_hour <= upto_hour)
    rows = db.execute(stmt.order_by(Observation.observation_hour)).all()
    if not rows:
        raise InputUnavailable("No hourly observations are stored for this patient.")
    df = pd.DataFrame([tuple(r) for r in rows], columns=["Hour"] + PHYSIO)
    df[PHYSIO] = df[PHYSIO].apply(pd.to_numeric, errors="coerce").astype("float64")
    df.insert(0, "Patient_ID", patient.id)
    df["Age"] = float(patient.age)
    df["Gender"] = float(patient.gender)
    return df


def preprocess(raw: pd.DataFrame, scaler, medians: dict) -> pd.DataFrame:
    """Same order as the notebook. `raw` holds the history of the patient(s) up to the hour."""
    df = raw.sort_values(["Patient_ID", "Hour"]).reset_index(drop=True).copy()
    for f in PHYSIO:                                                   # CELL-46
        df[f + "_missing"] = df[f].isna().astype(np.float32)
    df[PHYSIO] = df.groupby("Patient_ID")[PHYSIO].ffill()              # CELL-47: patient-wise forward fill
    df[PHYSIO] = df[PHYSIO].fillna(medians)                            #          saved training medians
    df[SCALING] = scaler.transform(df[SCALING])                        #          saved scaler (Gender not scaled)
    for f in PHYSIO:                                                   # CELL-56: deltas of the SCALED values
        df[f + "_delta"] = df.groupby("Patient_ID")[f].diff()
    df[DELTA] = df[DELTA].fillna(0.0)
    return df


def build_window(processed: pd.DataFrame, hour: int):
    """The 24 consecutive hours ending at `hour` -> dynamic [1,24,21], static [1,2]."""
    p = processed[processed["Hour"] <= hour]
    if p.empty or int(p["Hour"].iloc[-1]) != hour:
        raise InputUnavailable(f"No hourly observation is stored for hour {hour}.")
    if len(p) < LOOKBACK:
        raise InputUnavailable(f"Only {len(p)} hourly observation(s) exist up to hour {hour}; "
                               f"the model needs {LOOKBACK} consecutive hours.")
    w = p.iloc[-LOOKBACK:]
    if not np.all(np.diff(w["Hour"].to_numpy()) == 1):
        raise InputUnavailable(f"The {LOOKBACK} hours before hour {hour} are not consecutive "
                               "(an hourly record is missing), so the model input cannot be rebuilt.")
    return (w[DYNAMIC].to_numpy(dtype=np.float32)[None, :, :],
            w[STATIC].iloc[-1].to_numpy(dtype=np.float32)[None, :])


def all_windows(processed: pd.DataFrame):
    """Every prediction hour that has 24 consecutive stored hours (same rule as the notebook).
    -> list of (patient_id, hour, dynamic[24,21], static[2])"""
    out = []
    for pid, p in processed.groupby("Patient_ID"):
        p = p.sort_values("Hour")
        hours = p["Hour"].to_numpy()
        dyn = p[DYNAMIC].to_numpy(dtype=np.float32)
        stat = p[STATIC].to_numpy(dtype=np.float32)
        for i in range(LOOKBACK - 1, len(p)):
            if np.all(np.diff(hours[i - LOOKBACK + 1: i + 1]) == 1):
                out.append((pid, int(hours[i]), dyn[i - LOOKBACK + 1: i + 1], stat[i]))
    return out


# ---------------------------------------------------------------- the trained model ----------

def load_artifacts():
    import joblib
    scaler = joblib.load(ARTIFACTS / SCALER_FILE)                       # trusted artifacts only (pickle)
    med = joblib.load(ARTIFACTS / MEDIANS_FILE)
    names = getattr(scaler, "feature_names_in_", None)
    if names is not None and list(names) != SCALING:
        raise RuntimeError(f"Scaler feature order {list(names)} does not match {SCALING}")
    return scaler, {k: float(med[k]) for k in PHYSIO}


def load_model():
    import torch
    import torch.nn as nn

    class SepsisLSTM_TrendAware(nn.Module):                            # identical to the notebook
        def __init__(self, dynamic_input_size=21, static_input_size=2, lstm_hidden_size=32,
                     static_hidden_size=16, fusion_hidden_size=32, dropout=0.3):
            super().__init__()
            self.lstm = nn.LSTM(input_size=dynamic_input_size, hidden_size=lstm_hidden_size,
                                num_layers=1, batch_first=True)
            self.static_fc = nn.Sequential(nn.Linear(static_input_size, static_hidden_size),
                                           nn.ReLU(), nn.Dropout(dropout))
            self.classifier = nn.Sequential(nn.Linear(lstm_hidden_size + static_hidden_size, fusion_hidden_size),
                                            nn.ReLU(), nn.Dropout(dropout), nn.Linear(fusion_hidden_size, 1))

        def forward(self, dynamic_x, static_x):
            _, (hidden, _) = self.lstm(dynamic_x)
            combined = torch.cat([hidden[-1], self.static_fc(static_x)], dim=1)
            return self.classifier(combined).squeeze(1)                # logits

    ckpt = torch.load(ARTIFACTS / CHECKPOINT, map_location="cpu", weights_only=False)   # your own trusted file
    model = SepsisLSTM_TrendAware()
    model.load_state_dict(ckpt["model_state_dict"], strict=True)
    model.eval()
    return torch, model


class LivePredictor:
    """Loads the trained model, scaler and medians once and turns 24-hour windows into probabilities."""

    def __init__(self):
        self.torch, self.model = load_model()
        self.scaler, self.medians = load_artifacts()

    def predict(self, dynamic: np.ndarray, static: np.ndarray) -> np.ndarray:
        torch = self.torch
        out = []
        with torch.no_grad():
            for i in range(0, len(dynamic), 256):
                d = torch.tensor(dynamic[i:i + 256], dtype=torch.float32)
                s = torch.tensor(static[i:i + 256], dtype=torch.float32)
                out.append(torch.sigmoid(self.model(d, s)).cpu().numpy().reshape(-1))
        return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


_predictor = None
_lock = threading.Lock()


def get_predictor() -> LivePredictor:
    global _predictor
    with _lock:
        if _predictor is None:
            _predictor = LivePredictor()
        return _predictor