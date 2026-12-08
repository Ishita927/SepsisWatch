# # from app.models import Patient
# # from app.agent.tools import (get_latest_prediction, get_patient_shap, get_patient_history,
# #                              get_risk_trend, get_vital_trends, search_clinical_references,
# #                              get_previous_reports)

# # # Taken from your own evaluation of the test set
# # MODEL_INFO = {
# #     "model": "Trend-aware LSTM, 24-hour lookback",
# #     "status": "Research model, not clinically validated",
# #     "test_roc_auc": 0.6959,
# #     "test_precision_at_threshold": 0.08,
# #     "test_recall_at_threshold": 0.3505,
# #     "note": "At the configured threshold most positive alerts are false positives.",
# # }


# # def build_context(db, patient_id, prediction_id=None):
# #     if db.get(Patient, patient_id) is None:
# #         raise LookupError(f"Patient {patient_id} not found")

# #     prediction = get_latest_prediction(db, patient_id, prediction_id)
# #     if prediction is None:
# #         raise LookupError("No predictions found for this patient")

# #     hour = prediction["prediction_hour"]
# #     history = get_patient_history(db, patient_id, up_to_hour=hour)
# #     trend = get_risk_trend(db, patient_id, up_to_hour=hour)
# #     shap = get_patient_shap(db, prediction["prediction_id"])
# #     vitals = get_vital_trends(db, patient_id)
# #     query = "sepsis early warning risk " + " ".join(f["feature"] for f in shap["features"])
# #     refs = search_clinical_references(query)
# #     previous = get_previous_reports(db, patient_id)

# #     # Missing information is decided by the backend, not guessed by Gemini
# #     missing = ["No clinical notes, medication or diagnosis information is available to the system"]
# #     if not shap["available"]:
# #         missing.append("No SHAP explanation is stored for this prediction")
# #     if not vitals["available"]:
# #         missing.append("No raw vital-sign or laboratory observations are stored for this patient")
# #     if not refs:
# #         missing.append("No approved clinical references were retrieved")
# #     if len(history["risk_history"]) < 3:
# #         missing.append("Fewer than 3 predictions are available, so the trend is unreliable")

# #     return {
# #         "patient": history["patient"],
# #         "prediction": prediction,
# #         "risk_history": history["risk_history"],
# #         "risk_trend": trend,
# #         "shap": shap,
# #         "vitals": vitals,
# #         "clinical_references": refs,
# #         "previous_reports": previous,
# #         "model_info": MODEL_INFO,
# #         "missing_information": missing,
# #     }

# """Collects evidence from the tools and assembles ONE context object for Gemini.
# Every piece of evidence gets an ID; the model must cite these IDs and the validator checks them."""
# import time

# from app.agent.analysis import reference_query_terms

# # Facts about the research model, computed from the project's own test CSV
# # (data/test_set_predictions.csv: 35,010 hourly predictions, 1,613 patients).
# # NOT clinical validation.
# MODEL_CONTEXT = {
#     "roc_auc": 0.696,
#     "average_precision": 0.0716,
#     "threshold": 0.33,
#     "precision_at_threshold_pct": 8.0,
#     "recall_at_threshold_pct": 35.1,
#     "inputs": "7 vital signs (HR, O2Sat, Temp, SBP, MAP, DBP, Resp), their missingness flags, "
#               "their hour-to-hour changes, age and gender over a 24-hour window",
#     "source": "research test set; not clinical validation",
# }


# def _call(trace: list, name: str, fn, *args, **kwargs):
#     t0 = time.perf_counter()
#     try:
#         out = fn(*args, **kwargs)
#         trace.append({"tool": name, "ok": True, "ms": round((time.perf_counter() - t0) * 1000, 1)})
#         return out
#     except Exception as e:
#         trace.append({"tool": name, "ok": False, "error": str(e)[:200],
#                       "ms": round((time.perf_counter() - t0) * 1000, 1)})
#         raise


# def build_context(tools, patient_id: int, prediction_hour: int, trace: list) -> dict:
#     latest = _call(trace, "get_latest_prediction", tools.get_latest_prediction, patient_id, prediction_hour)
#     pred, patient = latest["prediction"], latest["patient"]

#     history = _call(trace, "get_patient_history", tools.get_patient_history, patient_id, prediction_hour)
#     trend = _call(trace, "get_risk_trend", tools.get_risk_trend, patient_id, prediction_hour, pred["threshold"])
#     shap = _call(trace, "get_patient_shap", tools.get_patient_shap, pred["prediction_id"])
#     vitals = _call(trace, "get_vital_trends", tools.get_vital_trends, patient_id, prediction_hour)
#     previous = _call(trace, "get_previous_reports", tools.get_previous_reports, patient_id, prediction_hour)

#     terms = reference_query_terms([f["feature"] for f in shap["features"]], trend["label"])
#     refs = _call(trace, "search_clinical_references", tools.search_clinical_references, terms)

#     # ---- facts the report must state as missing (deterministic, not left to the model) ----
#     missing = [
#         "Laboratory results, medications, comorbidities and clinical notes are not available to the "
#         "model or to this report.",
#     ]
#     if not shap["available"]:
#         missing.append("A detailed SHAP explanation has not been calculated for this prediction.")
#     if not vitals["available"]:
#         missing.append("No hourly vital-sign observations are stored, so observed vital-sign trends "
#                        "cannot be reported.")
#     if trend["label"] == "insufficient_data":
#         missing.append("Fewer than 3 stored predictions in the last 12 hours, so a risk trend cannot "
#                        "be determined.")
#     elif trend.get("missing_hours_in_window"):
#         missing.append(f"{trend['missing_hours_in_window']} hour(s) in the trend window have no stored "
#                        "prediction.")
#     if patient["age"] is None or patient["gender_code"] is None:
#         missing.append("Age and/or gender are not stored for this patient.")
#     if not refs:
#         missing.append("No approved clinical references matched this case.")

#     # ---- evidence index: the only IDs the model may cite ----
#     ev = {
#         "E-PRED": f"Stored LSTM prediction at hour {pred['hour']}: probability "
#                   f"{pred['risk_probability']:.4f}, threshold {pred['threshold']}, model {pred['model_version']}",
#         "E-HISTORY": f"{len(history)} stored predictions up to hour {pred['hour']}",
#         "E-TREND": f"Risk trend computed from stored predictions: {trend['label']}",
#         "E-MODEL": "Research test-set performance of the LSTM (not clinical validation)",
#         "E-MISSING": "Information that is not available for this report",
#     }
#     for f in shap["features"]:
#         ev[f"E-SHAP-{f['feature']}"] = (f"SHAP contribution of {f['feature']}: {f['shap_value']:+.5f} "
#                                         f"({f['direction']}), rank {f['rank']}")
#     if vitals["available"]:
#         ev["E-VITALS"] = f"Stored hourly vital signs, last {vitals['window_hours']} hours up to hour {pred['hour']}"
#     for r in previous:
#         ev[f"E-PREV-{r['report_id']}"] = f"Earlier report #{r['report_id']} for hour {r['prediction_hour']}"
#     for r in refs:
#         ev[f"E-REF-{r['reference_id']}"] = f"Approved reference: {r['title']}"

#     return {
#         "patient": patient,
#         "prediction": pred,
#         "risk_trend": trend,
#         "risk_history": history,
#         "shap": shap,
#         "vital_trends": vitals,
#         "previous_reports": previous,
#         "clinical_references": refs,
#         "model_context": MODEL_CONTEXT,
#         "missing_information": missing,
#         "evidence_index": ev,
#     }



from app.agent.tools import (get_latest_prediction, get_patient_history, get_patient_shap,
                             get_previous_reports, get_risk_trend, get_vital_trends,
                             search_clinical_references)
from app.models import Patient

MODEL_INFO = {
    "model": "Trend-aware LSTM, 24-hour lookback",
    "inputs": "7 vital signs (HR, O2Sat, Temp, SBP, MAP, DBP, Resp), a missing-measurement flag and an "
              "hourly change for each, plus Age and Gender. No laboratory values are used by the model.",
    "status": "Research model, not clinically validated",
    "test_roc_auc": 0.6959,
    "test_precision_at_threshold": 0.08,
    "test_recall_at_threshold": 0.3505,
    "note": "At the configured threshold most positive alerts are false positives.",
}

FEATURE_GLOSSARY = {
    "HR, O2Sat, Temp, SBP, MAP, DBP, Resp":
        "Heart rate, oxygen saturation, temperature, systolic, mean arterial and diastolic blood pressure, "
        "respiratory rate (standardised before the model sees them).",
    "<vital>_missing":
        "1 when that vital sign was NOT measured in that hour, otherwise 0. A contribution here reflects how "
        "often the patient was measured, not the physiology.",
    "<vital>_delta": "Change of the vital sign compared with the previous hour (a trend feature).",
    "Age, Gender": "Static features, the same for the whole window. The Gender coding is not documented: do not interpret it.",
    "SHAP units": "SHAP values are in probability units. +0.05 means the feature pushed the model probability up "
                  "by about 5 percentage points relative to baseline_probability; negative values pushed it down. "
                  "baseline_probability + shap_total is approximately the patient's predicted probability.",
    "SHAP window": "24 hourly steps ending at the prediction hour. 'hour' values are real hour numbers.",
}


def _add_temporal(shap: dict, prediction_hour: int) -> None:
    """Attach hour-by-hour values and Python-computed summaries to each dynamic SHAP feature."""
    for f in shap["features"]:
        series = shap["temporal"].get(f["feature"])
        if not series:
            continue
        vals = [p["value"] for p in series]
        strongest = max(series, key=lambda p: abs(p["value"]))
        f["hourly"] = [{"hour": prediction_hour - 24 + p["step"], "value": p["value"]} for p in series]
        f["temporal_summary"] = {
            "strongest_hour": prediction_hour - 24 + strongest["step"],
            "strongest_value": strongest["value"],
            "sum_first_12_hours": round(sum(vals[:12]), 5),
            "sum_last_12_hours": round(sum(vals[12:]), 5),
            "hours_pushing_up": sum(1 for v in vals if v > 0),
            "hours_pushing_down": sum(1 for v in vals if v < 0),
        }


def build_context(db, patient_id, prediction_id=None):
    if db.get(Patient, patient_id) is None:
        raise LookupError(f"Patient {patient_id} not found")

    prediction = get_latest_prediction(db, patient_id, prediction_id)
    if prediction is None:
        raise LookupError("No predictions found for this patient")

    hour = prediction["prediction_hour"]
    history = get_patient_history(db, patient_id, up_to_hour=hour)
    trend = get_risk_trend(db, patient_id, up_to_hour=hour)
    shap = get_patient_shap(db, prediction["prediction_id"])
    if shap["available"]:
        _add_temporal(shap, hour)
    shap.pop("temporal", None)                       # the raw copy is no longer needed
    vitals = get_vital_trends(db, patient_id, up_to_hour=hour)
    query = "sepsis early warning risk " + " ".join(f["feature"] for f in shap["features"])
    refs = search_clinical_references(query)
    previous = get_previous_reports(db, patient_id)

    missing = ["No clinical notes, medication, laboratory or diagnosis information is available to the system"]
    if not shap["available"]:
        missing.append("No SHAP explanation is stored for this prediction")
    if not vitals["available"]:
        missing.append("No raw vital-sign observations are stored for this patient")
    if not refs:
        missing.append("No approved clinical references were retrieved")
    if len(history["risk_history"]) < 3:
        missing.append("Fewer than 3 predictions are available, so the trend is unreliable")

    return {
        "patient": history["patient"],
        "prediction": prediction,
        "risk_history": history["risk_history"],
        "risk_trend": trend,
        "shap": shap,
        "feature_glossary": FEATURE_GLOSSARY,
        "observed_vitals": vitals,
        "clinical_references": refs,
        "previous_reports": previous,
        "model_info": MODEL_INFO,
        "missing_information": missing,
    }