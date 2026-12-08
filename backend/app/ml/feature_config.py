PATIENT_ID = "Patient_ID"
HOUR = "Hour"

PHYSIO_FEATURES = ["HR", "O2Sat", "Temp", "SBP", "MAP", "DBP", "Resp"]
MISSING_FEATURES = [f + "_missing" for f in PHYSIO_FEATURES]
DELTA_FEATURES = [f + "_delta" for f in PHYSIO_FEATURES]

# Order matters: this is the order the LSTM was trained on (21 features)
DYNAMIC_FEATURES = PHYSIO_FEATURES + MISSING_FEATURES + DELTA_FEATURES

STATIC_FEATURES = ["Age", "Gender"]

# Order used when the StandardScaler was fitted (8 features)
SCALING_FEATURES = PHYSIO_FEATURES + ["Age"]

LOOKBACK = 24

N_DYNAMIC = len(DYNAMIC_FEATURES)                 # 21
ALL_FEATURES = DYNAMIC_FEATURES + STATIC_FEATURES  # 23, same order as your SHAP CSV

FEATURE_GROUPS = {
    **{f: "vital" for f in PHYSIO_FEATURES},
    **{f: "missingness" for f in MISSING_FEATURES},
    **{f: "trend" for f in DELTA_FEATURES},
    "Age": "static",
    "Gender": "static",
}