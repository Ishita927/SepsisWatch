# # import json
# # from pathlib import Path

# # from app.models import (Patient, Prediction, ModelVersion, ShapExplanation,
# #                         Observation, AIReport)

# # REFERENCES_FILE = (Path(__file__).resolve().parents[3]
# #                    / "data" / "clinical_references" / "references.json")


# # def _col(model, *names):
# #     for n in names:
# #         if hasattr(model, n):
# #             return getattr(model, n)
# #     raise AttributeError(f"{model.__name__} has none of {names}")


# # def _get(obj, *names, default=None):
# #     for n in names:
# #         if hasattr(obj, n):
# #             return getattr(obj, n)
# #     return default


# # PRED_HOUR = _col(Prediction, "prediction_hour", "hour")
# # PRED_PROB = _col(Prediction, "risk_probability", "predicted_probability", "probability")


# # # ---------- Tool 1: Prediction Retrieval ----------
# # def get_latest_prediction(db, patient_id, prediction_id=None):
# #     q = db.query(Prediction).filter(Prediction.patient_id == patient_id)
# #     if prediction_id is not None:
# #         q = q.filter(Prediction.id == prediction_id)
# #     pred = q.order_by(PRED_HOUR.desc()).first()
# #     if pred is None:
# #         return None
# #     mv = db.get(ModelVersion, pred.model_version_id)
# #     threshold = _get(pred, "threshold", default=_get(mv, "threshold"))
# #     # The true label (actual_label) is deliberately NOT included:
# #     # the agent must not see hindsight.
# #     return {
# #         "prediction_id": pred.id,
# #         "prediction_hour": int(_get(pred, "prediction_hour", "hour")),
# #         "risk_probability": round(float(_get(pred, "risk_probability",
# #                                   "predicted_probability", "probability")), 4),
# #         "threshold": float(threshold),
# #         "predicted_label": int(pred.predicted_label),
# #         "model_version": str(_get(mv, "version_name", "name", "version", default="unknown")),
# #     }


# # # ---------- Tool 2: SHAP Retrieval ----------
# # def get_patient_shap(db, prediction_id, top_n=8):
# #     rows = (db.query(ShapExplanation)
# #               .filter(ShapExplanation.prediction_id == prediction_id)
# #               .order_by(ShapExplanation.absolute_shap_value.desc())
# #               .limit(top_n).all())
# #     if not rows:
# #         return {"available": False, "features": []}
# #     return {
# #         "available": True,
# #         "features": [{
# #             "feature": r.feature_name,
# #             "shap_value": round(float(r.shap_value), 5),
# #             "direction": r.direction or ("positive" if r.shap_value >= 0 else "negative"),
# #         } for r in rows],
# #     }


# # # ---------- Tool 3: Patient History ----------
# # def get_patient_history(db, patient_id, up_to_hour=None, limit=24):
# #     patient = db.get(Patient, patient_id)
# #     q = db.query(Prediction).filter(Prediction.patient_id == patient_id)
# #     if up_to_hour is not None:
# #         q = q.filter(PRED_HOUR <= up_to_hour)
# #     rows = q.order_by(PRED_HOUR.desc()).limit(limit).all()[::-1]  # oldest first
# #     n_obs = db.query(Observation).filter(Observation.patient_id == patient_id).count()
# #     return {
# #         "patient": {
# #             "patient_code": str(_get(patient, "patient_code", "code")),
# #             "age": _get(patient, "age"),
# #             "gender_code": _get(patient, "gender"),  # encoding not documented: do not interpret
# #         },
# #         "risk_history": [{"hour": int(_get(r, "prediction_hour", "hour")),
# #                           "probability": round(float(_get(r, "risk_probability",
# #                                                "predicted_probability", "probability")), 4)}
# #                          for r in rows],
# #         "stored_observation_count": n_obs,
# #     }


# # # ---------- Tool 4: Risk Trend (computed in Python, not by Gemini) ----------
# # def get_risk_trend(db, patient_id, up_to_hour=None, window=6, threshold=0.05):
# #     q = db.query(Prediction).filter(Prediction.patient_id == patient_id)
# #     if up_to_hour is not None:
# #         q = q.filter(PRED_HOUR <= up_to_hour)
# #     rows = q.order_by(PRED_HOUR.desc()).limit(window).all()[::-1]
# #     probs = [float(_get(r, "risk_probability", "predicted_probability", "probability"))
# #              for r in rows]
# #     if len(probs) < 3:
# #         return {"trajectory": "insufficient_data", "points_used": len(probs)}
# #     change = probs[-1] - probs[0]
# #     trajectory = ("increasing" if change >= threshold
# #                   else "decreasing" if change <= -threshold else "stable")
# #     return {
# #         "trajectory": trajectory,
# #         "points_used": len(probs),
# #         "first_probability": round(probs[0], 4),
# #         "last_probability": round(probs[-1], 4),
# #         "change": round(change, 4),
# #         "peak_probability": round(max(probs), 4),
# #         "rule": f"change over last {len(probs)} predictions; +/-{threshold} counts as stable",
# #     }


# # # ---------- Tool 5: Vital Trends (only if observations are stored) ----------
# # VITAL_FIELDS = ["heart_rate", "oxygen_saturation", "temperature", "systolic_bp",
# #                 "mean_arterial_pressure", "diastolic_bp", "respiratory_rate"]


# # def get_vital_trends(db, patient_id, limit=12):
# #     rows = (db.query(Observation).filter(Observation.patient_id == patient_id)
# #               .order_by(Observation.observation_hour.desc()).limit(limit).all()[::-1])
# #     if not rows:
# #         return {"available": False, "observations": []}
# #     return {"available": True, "observations": [
# #         {"hour": r.observation_hour,
# #          **{f: getattr(r, f) for f in VITAL_FIELDS if hasattr(r, f)}} for r in rows]}


# # # ---------- Tool 6: Clinical References (approved local file only) ----------
# # def search_clinical_references(query, top_k=3):
# #     if not REFERENCES_FILE.exists():
# #         return []
# #     refs = json.loads(REFERENCES_FILE.read_text(encoding="utf-8"))
# #     words = {w.lower() for w in query.split() if len(w) > 2}
# #     scored = []
# #     for ref in refs:
# #         text = " ".join([ref.get("title", ""), ref.get("excerpt", ""),
# #                          " ".join(ref.get("keywords", []))]).lower()
# #         score = sum(1 for w in words if w in text)
# #         if score > 0:
# #             scored.append((score, ref))
# #     scored.sort(key=lambda x: x[0], reverse=True)
# #     return [r for _, r in scored[:top_k]]


# # # ---------- Tool 7: Previous Reports ----------
# # def get_previous_reports(db, patient_id, limit=3):
# #     rows = (db.query(AIReport)
# #               .filter(AIReport.patient_id == patient_id, AIReport.status == "completed")
# #               .order_by(AIReport.created_at.desc()).limit(limit).all())
# #     return [{"report_id": r.id, "prediction_id": r.prediction_id,
# #              "created_at": r.created_at.isoformat() if r.created_at else None}
# #             for r in rows]


# """The agent's tools. Each returns plain, structured data from PostgreSQL.
# None of them ever returns the actual outcome label (predictions.true_label), and none
# looks at data after the prediction hour, so a replayed past hour cannot leak the future."""
# from sqlalchemy import func, or_, select
# from sqlalchemy.orm import Session

# from app.agent.analysis import TREND_WINDOW_HOURS, compute_risk_trend, select_excerpts
# from app.models import (AIReport, ClinicalReference, ModelVersion, Observation, Patient,
#                         Prediction, ShapExplanation)

# VITAL_COLUMNS = {
#     "HR": "heart_rate", "O2Sat": "oxygen_saturation", "Temp": "temperature",
#     "SBP": "systolic_bp", "MAP": "mean_arterial_pressure",
#     "DBP": "diastolic_bp", "Resp": "respiratory_rate",
# }
# SHAP_TOP_N = 10
# HISTORY_LIMIT = 24
# VITAL_WINDOW_HOURS = 24
# MAX_REFERENCES = 3


# class AgentTools:
#     def __init__(self, db: Session, model_version: ModelVersion):
#         self.db = db
#         self.mv = model_version

#     def get_latest_prediction(self, patient_id: int, prediction_hour: int) -> dict:
#         p = self.db.scalar(select(Prediction).where(
#             Prediction.patient_id == patient_id, Prediction.prediction_hour == prediction_hour,
#             Prediction.model_version_id == self.mv.id))
#         if p is None:
#             raise LookupError(f"No stored prediction for patient {patient_id} at hour {prediction_hour}")
#         pt = self.db.get(Patient, patient_id)
#         return {
#             "patient": {"patient_code": pt.patient_code,
#                         "age": None if pt.age is None else round(float(pt.age), 1),
#                         "gender_code": pt.gender,
#                         "icu_unit": pt.icu_unit},
#             "prediction": {
#                 "prediction_id": p.id, "hour": p.prediction_hour,
#                 "risk_probability": float(p.risk_probability), "threshold": float(p.threshold),
#                 "predicted_label": int(p.predicted_label),
#                 "above_threshold": bool(p.risk_probability >= p.threshold),
#                 "model_version": self.mv.version_name,
#             },
#         }

#     def get_patient_history(self, patient_id: int, upto_hour: int) -> list[dict]:
#         rows = self.db.execute(
#             select(Prediction.prediction_hour, Prediction.risk_probability, Prediction.threshold)
#             .where(Prediction.patient_id == patient_id, Prediction.model_version_id == self.mv.id,
#                    Prediction.prediction_hour <= upto_hour)
#             .order_by(Prediction.prediction_hour.desc()).limit(HISTORY_LIMIT)).all()
#         return [{"hour": r.prediction_hour, "probability": float(r.risk_probability),
#                  "above_threshold": bool(r.risk_probability >= r.threshold)} for r in reversed(rows)]

#     def get_risk_trend(self, patient_id: int, upto_hour: int, threshold: float) -> dict:
#         rows = self.db.execute(
#             select(Prediction.prediction_hour, Prediction.risk_probability)
#             .where(Prediction.patient_id == patient_id, Prediction.model_version_id == self.mv.id,
#                    Prediction.prediction_hour <= upto_hour,
#                    Prediction.prediction_hour >= upto_hour - TREND_WINDOW_HOURS)).all()
#         pts = [{"hour": r.prediction_hour, "probability": float(r.risk_probability)} for r in rows]
#         return compute_risk_trend(pts, upto_hour, threshold)

#     def get_patient_shap(self, prediction_id: int) -> dict:
#         rows = self.db.scalars(
#             select(ShapExplanation).where(ShapExplanation.prediction_id == prediction_id)
#             .order_by(ShapExplanation.absolute_shap_value.desc())).all()
#         if not rows:
#             return {"available": False, "features": [], "n_features_total": 0}
#         return {
#             "available": True,
#             "aggregation": "signed sum over the 24 hours before the prediction hour; positive raises "
#                            "the model output, negative lowers it",
#             "n_features_total": len(rows),
#             "features": [{"feature": r.feature_name, "group": r.feature_group,
#                           "shap_value": round(float(r.shap_value), 5), "direction": r.direction,
#                           "rank": i} for i, r in enumerate(rows[:SHAP_TOP_N], start=1)],
#         }

#     def get_vital_trends(self, patient_id: int, upto_hour: int) -> dict:
#         rows = self.db.scalars(
#             select(Observation).where(
#                 Observation.patient_id == patient_id,
#                 Observation.observation_hour <= upto_hour,
#                 Observation.observation_hour > upto_hour - VITAL_WINDOW_HOURS)
#             .order_by(Observation.observation_hour)).all()
#         if not rows:
#             return {"available": False, "reason": "No hourly observations are stored for this patient."}
#         feats = {}
#         for name, col in VITAL_COLUMNS.items():
#             vals = [(r.observation_hour, getattr(r, col)) for r in rows if getattr(r, col) is not None]
#             if not vals:
#                 feats[name] = {"n_observed": 0, "latest": None, "latest_hour": None, "min": None, "max": None}
#                 continue
#             nums = [v for _, v in vals]
#             feats[name] = {"n_observed": len(vals), "latest": round(float(vals[-1][1]), 2),
#                            "latest_hour": vals[-1][0], "min": round(float(min(nums)), 2),
#                            "max": round(float(max(nums)), 2)}
#         return {"available": True, "window_hours": VITAL_WINDOW_HOURS,
#                 "n_hours_with_rows": len(rows), "features": feats}

#     def search_clinical_references(self, terms: list[str]) -> list[dict]:
#         if not terms:
#             return []
#         conds = [or_(ClinicalReference.content_text.ilike(f"%{t}%"),
#                      ClinicalReference.title.ilike(f"%{t}%")) for t in terms]
#         rows = self.db.scalars(select(ClinicalReference).where(
#             ClinicalReference.approved.is_(True), or_(*conds)).limit(50)).all()

#         def score(r):
#             blob = f"{r.title} {r.content_text or ''}".lower()
#             return sum(blob.count(t.lower()) for t in terms)

#         out = []
#         for r in sorted(rows, key=score, reverse=True)[:MAX_REFERENCES]:
#             excerpt = select_excerpts(r.content_text or "", terms) or (r.content_text or "")[:600]
#             out.append({"reference_id": r.id, "title": r.title, "source": r.source,
#                         "url": r.url, "excerpt": excerpt})
#         return out

#     def get_previous_reports(self, patient_id: int, before_hour: int) -> list[dict]:
#         rows = self.db.execute(
#             select(AIReport, Prediction).join(Prediction, Prediction.id == AIReport.prediction_id)
#             .where(AIReport.patient_id == patient_id, AIReport.status == "completed",
#                    Prediction.prediction_hour < before_hour)
#             .order_by(Prediction.prediction_hour.desc(), AIReport.id.desc()).limit(10)).all()
#         out, seen = [], set()
#         for rep, pred in rows:
#             if pred.id in seen:
#                 continue
#             seen.add(pred.id)
#             traj = ((rep.report_json or {}).get("risk_interpretation") or {}).get("risk_trajectory")
#             out.append({"report_id": rep.id, "prediction_hour": pred.prediction_hour,
#                         "risk_probability": float(pred.risk_probability),
#                         "trajectory": traj, "risk_summary": rep.risk_summary})
#             if len(out) == 3:
#                 break
#         return out


# # Kept for routers/dashboard.py, which imports these two names from this module.
# PRED_HOUR = Prediction.prediction_hour
# PRED_PROB = Prediction.risk_probability


import json
from pathlib import Path

from sqlalchemy import exists

from app.models import (AIReport, ModelVersion, Observation, Patient,
                        Prediction, ShapExplanation)

import logging

log = logging.getLogger(__name__)

REFERENCES_FILE = (Path(__file__).resolve().parents[3]
                   / "data" / "clinical_references" / "references.json")

STATIC_FEATURES = {"Age", "Gender"}
SHAP_TOP_N = 12            # how many SHAP features the report explains (maximum 23)
VITAL_FIELDS = ["heart_rate", "oxygen_saturation", "temperature", "systolic_bp",
                "mean_arterial_pressure", "diastolic_bp", "respiratory_rate"]
VITAL_UNITS = {"heart_rate": "bpm", "oxygen_saturation": "%", "temperature": "degrees C",
               "systolic_bp": "mmHg", "mean_arterial_pressure": "mmHg",
               "diastolic_bp": "mmHg", "respiratory_rate": "breaths/min"}


def _col(model, *names):
    for n in names:
        if hasattr(model, n):
            return getattr(model, n)
    raise AttributeError(f"{model.__name__} has none of {names}")


def _get(obj, *names, default=None):
    for n in names:
        if hasattr(obj, n):
            return getattr(obj, n)
    return default


PRED_HOUR = _col(Prediction, "prediction_hour", "hour")
PRED_PROB = _col(Prediction, "risk_probability", "predicted_probability", "probability")


def _prob(pred) -> float:
    return float(getattr(pred, PRED_PROB.key))


def _hour(pred) -> int:
    return int(getattr(pred, PRED_HOUR.key))


# ---------- Tool 1: Prediction retrieval ----------
def get_latest_prediction(db, patient_id, prediction_id=None):
    q = db.query(Prediction).filter(Prediction.patient_id == patient_id)
    if prediction_id is not None:
        pred = q.filter(Prediction.id == prediction_id).first()
    else:
        # Prefer the latest prediction that HAS a stored SHAP explanation
        has_shap = exists().where(ShapExplanation.prediction_id == Prediction.id)
        pred = q.filter(has_shap).order_by(PRED_HOUR.desc()).first()
        if pred is None:
            pred = q.order_by(PRED_HOUR.desc()).first()
    if pred is None:
        return None
    mv = db.get(ModelVersion, pred.model_version_id)
    threshold = _get(pred, "threshold", default=None)
    if threshold is None:
        threshold = _get(mv, "threshold", default=0.33)
    # The true label is deliberately NOT included: the agent must not see hindsight.
    return {
        "prediction_id": pred.id,
        "prediction_hour": _hour(pred),
        "risk_probability": round(_prob(pred), 4),
        "threshold": float(threshold),
        "predicted_label": int(pred.predicted_label),
        "model_version": str(_get(mv, "version_name", "name", "version", default="unknown")),
    }


# ---------- Tool 2: SHAP retrieval (24-hour totals + hour-by-hour values) ----------
def get_patient_shap(db, prediction_id, top_n=SHAP_TOP_N):
    base = db.query(ShapExplanation).filter(ShapExplanation.prediction_id == prediction_id)
    totals = base.filter(ShapExplanation.aggregation_method.in_(["sum_24h", "static"])).all()
    if not totals:
        return {"available": False, "baseline_probability": None, "shap_total": None,
                "features": [], "temporal": {}}

    top = sorted(totals, key=lambda r: abs(float(r.shap_value)), reverse=True)[:top_n]
    baseline_row = base.filter(ShapExplanation.aggregation_method == "baseline").first()

    dynamic_names = [r.feature_name for r in top if r.feature_name not in STATIC_FEATURES]
    hourly = []
    if dynamic_names:
        hourly = (base.filter(ShapExplanation.hour_step.isnot(None),
                              ShapExplanation.feature_name.in_(dynamic_names))
                      .order_by(ShapExplanation.feature_name, ShapExplanation.hour_step).all())
    temporal = {}
    for h in hourly:
        temporal.setdefault(h.feature_name, []).append(
            {"step": h.hour_step, "value": round(float(h.shap_value), 5)})

    return {
        "available": True,
        "baseline_probability": round(float(baseline_row.shap_value), 4) if baseline_row else None,
        "shap_total": round(sum(float(r.shap_value) for r in totals), 4),
        "features": [{
            "feature": r.feature_name,
            "kind": "static" if r.feature_name in STATIC_FEATURES else "dynamic",
            "shap_value": round(float(r.shap_value), 5),
            "direction": "positive" if float(r.shap_value) >= 0 else "negative",
        } for r in top],
        "temporal": temporal,
    }


# ---------- Tool 3: Patient history ----------
def get_patient_history(db, patient_id, up_to_hour=None, limit=24):
    patient = db.get(Patient, patient_id)
    q = db.query(Prediction).filter(Prediction.patient_id == patient_id)
    if up_to_hour is not None:
        q = q.filter(PRED_HOUR <= up_to_hour)
    rows = q.order_by(PRED_HOUR.desc()).limit(limit).all()[::-1]       # oldest first
    n_obs = db.query(Observation).filter(Observation.patient_id == patient_id).count()
    return {
        "patient": {
            "patient_code": str(_get(patient, "patient_code", "code")),
            "age": _get(patient, "age"),
            "gender_code": _get(patient, "gender"),   # encoding not documented: do not interpret
        },
        "risk_history": [{"hour": _hour(r), "probability": round(_prob(r), 4)} for r in rows],
        "stored_observation_count": n_obs,
    }


# ---------- Tool 4: Risk trend (computed in Python, not by Gemini) ----------
def get_risk_trend(db, patient_id, up_to_hour=None, window=6, threshold=0.05):
    q = db.query(Prediction).filter(Prediction.patient_id == patient_id)
    if up_to_hour is not None:
        q = q.filter(PRED_HOUR <= up_to_hour)
    rows = q.order_by(PRED_HOUR.desc()).limit(window).all()[::-1]
    probs = [_prob(r) for r in rows]
    if len(probs) < 3:
        return {"trajectory": "insufficient_data", "points_used": len(probs)}
    change = probs[-1] - probs[0]
    trajectory = ("increasing" if change >= threshold
                  else "decreasing" if change <= -threshold else "stable")
    return {
        "trajectory": trajectory,
        "points_used": len(probs),
        "first_probability": round(probs[0], 4),
        "last_probability": round(probs[-1], 4),
        "change": round(change, 4),
        "peak_probability": round(max(probs), 4),
        "rule": f"change over the last {len(probs)} predictions; +/-{threshold} counts as stable",
    }


# ---------- Tool 5: Vital trends (only measured values; Python-computed summaries) ----------
def get_vital_trends(db, patient_id, up_to_hour=None, window=24):
    q = db.query(Observation).filter(Observation.patient_id == patient_id)
    if up_to_hour is not None:
        q = q.filter(Observation.observation_hour <= up_to_hour,
                     Observation.observation_hour > up_to_hour - window)
    rows = q.order_by(Observation.observation_hour.desc()).limit(window).all()[::-1]
    if not rows:
        return {"available": False, "units": VITAL_UNITS, "observations": [], "summary": {}}

    summary = {}
    for f in VITAL_FIELDS:
        vals = [(r.observation_hour, getattr(r, f)) for r in rows
                if hasattr(r, f) and getattr(r, f) is not None]
        if not vals:
            continue
        nums = [v for _, v in vals]
        summary[f] = {
            "first": round(float(vals[0][1]), 2), "first_hour": vals[0][0],
            "last": round(float(vals[-1][1]), 2), "last_hour": vals[-1][0],
            "change": round(float(vals[-1][1]) - float(vals[0][1]), 2),
            "min": round(float(min(nums)), 2), "max": round(float(max(nums)), 2),
            "measured_hours": len(nums),
        }
    return {
        "available": True,
        "units": VITAL_UNITS,
        "note": "Only hours in which the value was actually measured are listed; other hours are missing.",
        "observations": [{"hour": r.observation_hour,
                          **{f: getattr(r, f) for f in VITAL_FIELDS if hasattr(r, f)}} for r in rows],
        "summary": summary,
    }


# ---------- Tool 6: Clinical references (approved local file only) ----------
# def search_clinical_references(query, top_k=3):
#     if not REFERENCES_FILE.exists():
#         return []
#     refs = json.loads(REFERENCES_FILE.read_text(encoding="utf-8"))
#     words = {w.lower() for w in query.split() if len(w) > 2}
#     scored = []
#     for ref in refs:
#         text = " ".join([ref.get("title", ""), ref.get("excerpt", ""),
#                          " ".join(ref.get("keywords", []))]).lower()
#         score = sum(1 for w in words if w in text)
#         if score > 0:
#             scored.append((score, ref))
#     scored.sort(key=lambda x: x[0], reverse=True)
#     return [r for _, r in scored[:top_k]]

def search_clinical_references(query, top_k=3):
    if not REFERENCES_FILE.exists():
        return []
    try:
        text = REFERENCES_FILE.read_text(encoding="utf-8-sig").strip()   # utf-8-sig also accepts a BOM
        refs = json.loads(text) if text else []
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("references.json could not be read (%s); continuing without references", exc)
        return []
    if not isinstance(refs, list):
        return []
    words = {w.lower() for w in query.split() if len(w) > 2}
    scored = []
    for ref in refs:
        text = " ".join([ref.get("title", ""), ref.get("excerpt", ""),
                         " ".join(ref.get("keywords", []))]).lower()
        score = sum(1 for w in words if w in text)
        if score > 0:
            scored.append((score, ref))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in scored[:top_k]]


# ---------- Tool 7: Previous reports (metadata only) ----------
def get_previous_reports(db, patient_id, limit=3):
    rows = (db.query(AIReport)
              .filter(AIReport.patient_id == patient_id, AIReport.status == "completed")
              .order_by(AIReport.created_at.desc()).limit(limit).all())
    return [{"report_id": r.id, "prediction_id": r.prediction_id,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]