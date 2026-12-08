import numpy as np
import pandas as pd

from app.ml.feature_config import (
    DELTA_FEATURES, DYNAMIC_FEATURES, HOUR, LOOKBACK, MISSING_FEATURES,
    PATIENT_ID, PHYSIO_FEATURES, SCALING_FEATURES, STATIC_FEATURES,
)
from app.ml.model_loader import ModelBundle

REQUIRED_COLUMNS = [PATIENT_ID, HOUR] + PHYSIO_FEATURES + ["Age", "Gender"]


class InsufficientHistoryError(ValueError):
    """Not enough consecutive hourly records to build a 24-hour window."""


def preprocess_history(raw: pd.DataFrame, bundle: ModelBundle) -> pd.DataFrame:
    """Apply the notebook's preprocessing to the FULL history of one or more patients.

    Run this on all stored hours for a patient, not just the last 24 rows:
    forward-fill and the first-row delta depend on earlier records.
    """
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    df = raw[REQUIRED_COLUMNS].copy()
    for c in PHYSIO_FEATURES + ["Age", "Gender", HOUR]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    if df[[PATIENT_ID, HOUR, "Age", "Gender"]].isna().any().any():
        raise ValueError("Patient_ID, Hour, Age and Gender must not be missing")

    df = df.sort_values([PATIENT_ID, HOUR]).reset_index(drop=True)
    if df.duplicated([PATIENT_ID, HOUR]).any():
        raise ValueError("Duplicate (Patient_ID, Hour) records found")

    # 1. Missingness indicators BEFORE any filling (1 = originally missing)
    for f in PHYSIO_FEATURES:
        df[f + "_missing"] = df[f].isna().astype(np.float32)

    # 2. Patient-wise forward fill (never crosses patients)
    df[PHYSIO_FEATURES] = df.groupby(PATIENT_ID)[PHYSIO_FEATURES].ffill()

    # 3. Saved TRAINING medians for whatever is still missing
    df[PHYSIO_FEATURES] = df[PHYSIO_FEATURES].fillna(value=bundle.medians)

    # 4. Saved scaler on 7 vitals + Age (Gender is NOT scaled)
    df[SCALING_FEATURES] = bundle.scaler.transform(df[SCALING_FEATURES])

    # 5. Deltas on SCALED values; first row of each patient -> 0
    for f in PHYSIO_FEATURES:
        df[f + "_delta"] = df.groupby(PATIENT_ID)[f].diff()
    df[DELTA_FEATURES] = df[DELTA_FEATURES].fillna(0.0)

    return df


def build_windows(processed: pd.DataFrame, last_only: bool = False):
    """Build [N, 24, 21] dynamic and [N, 2] static arrays.

    Windows containing an hour gap are skipped, as in training.
    last_only=True builds only the window ending at each patient's latest hour.
    Returns (dynamic, static, meta) where meta has Patient_ID and Prediction_Hour.
    """
    dyn_out, stat_out, meta = [], [], []

    for pid, patient in processed.groupby(PATIENT_ID):
        patient = patient.sort_values(HOUR).reset_index(drop=True)
        dyn = patient[DYNAMIC_FEATURES].values
        stat = patient[STATIC_FEATURES].values
        hours = patient[HOUR].values

        indices = [len(patient) - 1] if last_only else range(LOOKBACK - 1, len(patient))

        for i in indices:
            if i < LOOKBACK - 1:
                continue
            window_hours = hours[i - LOOKBACK + 1: i + 1]
            if not np.all(np.diff(window_hours) == 1):
                continue
            dyn_out.append(dyn[i - LOOKBACK + 1: i + 1])
            stat_out.append(stat[i])
            meta.append((pid, int(hours[i])))

    if not dyn_out:
        raise InsufficientHistoryError(
            f"Need {LOOKBACK} consecutive hourly records ending at the prediction hour."
        )

    return (
        np.asarray(dyn_out, dtype=np.float32),
        np.asarray(stat_out, dtype=np.float32),
        pd.DataFrame(meta, columns=[PATIENT_ID, "Prediction_Hour"]),
    )