# """Fill in real patient profiles (age, gender, ICU unit) and hourly vital signs from the ORIGINAL
# Dataset.csv for every patient already in the database.

# Run from backend/:
#     python -m scripts.import_patient_data "C:\\path\\to\\Dataset.csv"
#     python -m scripts.import_patient_data "C:\\path\\to\\Dataset.csv" --no-observations
# Safe to re-run.
# """
# import argparse

# import numpy as np
# import pandas as pd

# # PhysioNet/CinC 2019 coding: Unit1 = MICU flag, Unit2 = SICU flag.  Verify against your
# # dataset's documentation and edit here if your file differs.
# UNIT_LABELS = {"Unit1": "MICU", "Unit2": "SICU"}

# OBS_COLUMNS = {"HR": "heart_rate", "O2Sat": "oxygen_saturation", "Temp": "temperature",
#                "SBP": "systolic_bp", "MAP": "mean_arterial_pressure",
#                "DBP": "diastolic_bp", "Resp": "respiratory_rate"}
# NEEDED = ["Patient_ID", "Hour", "Age", "Gender", "Unit1", "Unit2", *OBS_COLUMNS]
# CHUNK = 5000


# def _num(v):
#     return None if pd.isna(v) else float(v)


# def prepare(raw: pd.DataFrame, id_map: dict[int, int]):
#     """id_map: dataset Patient_ID -> internal patients.id.
#     Returns (demographic rows for UPDATE, observation rows for INSERT, stats)."""
#     raw = raw.dropna(subset=["Patient_ID"]).copy()
#     raw["Patient_ID"] = raw["Patient_ID"].astype(int)
#     raw = raw[raw["Patient_ID"].isin(id_map)]
#     for c in ("Unit1", "Unit2"):
#         if c not in raw:
#             raw[c] = np.nan

#     first = raw.sort_values(["Patient_ID", "Hour"]).groupby("Patient_ID")[["Age", "Gender", "Unit1", "Unit2"]].first()
#     demo = []
#     for pid, r in first.iterrows():
#         unit = next((lab for col, lab in UNIT_LABELS.items() if r[col] == 1), None)
#         demo.append({"id": id_map[int(pid)], "age": _num(r["Age"]),
#                      "gender": None if pd.isna(r["Gender"]) else int(r["Gender"]), "icu_unit": unit})

#     obs = []
#     for r in raw.itertuples(index=False):
#         row = {"patient_id": id_map[int(r.Patient_ID)], "observation_hour": int(r.Hour)}
#         for src, dst in OBS_COLUMNS.items():
#             row[dst] = _num(getattr(r, src))
#         obs.append(row)
#     stats = {"patients_in_file": len(first), "patients_missing_from_file": len(id_map) - len(first),
#              "observation_rows": len(obs)}
#     return demo, obs, stats


# def main():
#     ap = argparse.ArgumentParser()
#     ap.add_argument("dataset")
#     ap.add_argument("--no-observations", action="store_true")
#     args = ap.parse_args()

#     from sqlalchemy import func, select, update
#     from sqlalchemy.dialects.postgresql import insert
#     from app.database import SessionLocal
#     from app.models import Observation, Patient

#     raw = pd.read_csv(args.dataset, usecols=lambda c: c in NEEDED)
#     missing_cols = [c for c in ("Patient_ID", "Hour", "Age", "Gender") if c not in raw.columns]
#     if missing_cols:
#         raise SystemExit(f"Dataset is missing required columns: {missing_cols}")

#     with SessionLocal() as db:
#         id_map = dict(db.execute(select(Patient.dataset_patient_id, Patient.id)
#                                  .where(Patient.dataset_patient_id.is_not(None))).all())
#         demo, obs, stats = prepare(raw, id_map)
#         print(stats)
#         if not demo:
#             raise SystemExit("No patient in the file matches the database. Is this the right Dataset.csv?")

#         db.execute(update(Patient), demo)
#         if not args.no_observations:
#             for i in range(0, len(obs), CHUNK):
#                 db.execute(insert(Observation).values(obs[i:i + CHUNK])
#                            .on_conflict_do_nothing(constraint="uq_observation_patient_hour"))
#         db.commit()

#         total = db.scalar(select(func.count()).select_from(Patient))
#         print(f"patients: {total} | with age: {db.scalar(select(func.count()).select_from(Patient).where(Patient.age.is_not(None)))}"
#               f" | with gender: {db.scalar(select(func.count()).select_from(Patient).where(Patient.gender.is_not(None)))}"
#               f" | with ICU unit: {db.scalar(select(func.count()).select_from(Patient).where(Patient.icu_unit.is_not(None)))}"
#               f" | observation rows: {db.scalar(select(func.count()).select_from(Observation))}")
#         print("ICU unit counts:", dict(db.execute(select(Patient.icu_unit, func.count()).group_by(Patient.icu_unit)).all()))


# if __name__ == "__main__":
#     main()

"""Fill in real patient profiles (age, gender, ICU unit) and hourly vital signs from the ORIGINAL
Dataset.csv for every patient already in the database.

Run from backend/:
    python -m scripts.import_patient_data "C:\\path\\to\\Dataset.csv"
    python -m scripts.import_patient_data "C:\\path\\to\\Dataset.csv" --no-observations
Safe to re-run.
"""
import argparse

import numpy as np
import pandas as pd

# PhysioNet/CinC 2019 coding: Unit1 = MICU flag, Unit2 = SICU flag.  Verify against your
# dataset's documentation and edit here if your file differs.
UNIT_LABELS = {"Unit1": "MICU", "Unit2": "SICU"}

OBS_COLUMNS = {"HR": "heart_rate", "O2Sat": "oxygen_saturation", "Temp": "temperature",
               "SBP": "systolic_bp", "MAP": "mean_arterial_pressure",
               "DBP": "diastolic_bp", "Resp": "respiratory_rate"}
NEEDED = ["Patient_ID", "Hour", "Age", "Gender", "Unit1", "Unit2", *OBS_COLUMNS]
CHUNK = 5000


def _num(v):
    return None if pd.isna(v) else float(v)


def prepare(raw: pd.DataFrame, id_map: dict[int, int]):
    """id_map: dataset Patient_ID -> internal patients.id.
    Returns (demographic rows for UPDATE, observation rows for INSERT, stats)."""
    raw = raw.dropna(subset=["Patient_ID"]).copy()
    raw["Patient_ID"] = raw["Patient_ID"].astype(int)
    raw = raw[raw["Patient_ID"].isin(id_map)]
    for c in ("Unit1", "Unit2"):
        if c not in raw:
            raw[c] = np.nan

    first = raw.sort_values(["Patient_ID", "Hour"]).groupby("Patient_ID")[["Age", "Gender", "Unit1", "Unit2"]].first()
    demo = []
    for pid, r in first.iterrows():
        unit = next((lab for col, lab in UNIT_LABELS.items() if r[col] == 1), None)
        demo.append({"id": id_map[int(pid)], "age": _num(r["Age"]),
                     "gender": None if pd.isna(r["Gender"]) else int(r["Gender"]), "icu_unit": unit})

    obs = []
    for r in raw.itertuples(index=False):
        row = {"patient_id": id_map[int(r.Patient_ID)], "observation_hour": int(r.Hour)}
        for src, dst in OBS_COLUMNS.items():
            row[dst] = _num(getattr(r, src))
        obs.append(row)
    stats = {"patients_in_file": len(first), "patients_missing_from_file": len(id_map) - len(first),
             "observation_rows": len(obs)}
    return demo, obs, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--no-observations", action="store_true")
    args = ap.parse_args()

    from sqlalchemy import func, select, update
    from sqlalchemy.dialects.postgresql import insert
    from app.database import SessionLocal
    from app.models import Observation, Patient

    raw = pd.read_csv(args.dataset, usecols=lambda c: c in NEEDED)
    missing_cols = [c for c in ("Patient_ID", "Hour", "Age", "Gender") if c not in raw.columns]
    if missing_cols:
        raise SystemExit(f"Dataset is missing required columns: {missing_cols}")

    with SessionLocal() as db:
        id_map = dict(db.execute(select(Patient.dataset_patient_id, Patient.id)
                                 .where(Patient.dataset_patient_id.is_not(None))).all())
        demo, obs, stats = prepare(raw, id_map)
        print(stats)
        if not demo:
            raise SystemExit("No patient in the file matches the database. Is this the right Dataset.csv?")

        db.execute(update(Patient), demo)
        if not args.no_observations:
            for i in range(0, len(obs), CHUNK):
                db.execute(insert(Observation).values(obs[i:i + CHUNK])
                           .on_conflict_do_nothing(constraint="uq_observation_patient_hour"))
        db.commit()

        total = db.scalar(select(func.count()).select_from(Patient))
        print(f"patients: {total} | with age: {db.scalar(select(func.count()).select_from(Patient).where(Patient.age.is_not(None)))}"
              f" | with gender: {db.scalar(select(func.count()).select_from(Patient).where(Patient.gender.is_not(None)))}"
              f" | with ICU unit: {db.scalar(select(func.count()).select_from(Patient).where(Patient.icu_unit.is_not(None)))}"
              f" | observation rows: {db.scalar(select(func.count()).select_from(Observation))}")
        print("ICU unit counts:", dict(db.execute(select(Patient.icu_unit, func.count()).group_by(Patient.icu_unit)).all()))


if __name__ == "__main__":
    main()