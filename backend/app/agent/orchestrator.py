# import logging
# from datetime import datetime, timezone

# from app.agent.context_builder import build_context
# from app.agent.gemini_client import GeminiConfigError, generate_llm_report
# from app.agent.prompts import build_user_prompt
# from app.agent.report_schema import FinalReport
# from app.agent.report_validator import validate_grounding
# from app.config import settings
# from app.models import AIReport

# log = logging.getLogger(__name__)

# DISCLAIMER = "AI-generated decision support report. Clinical review required."


# def _assemble_final(context: dict, llm) -> dict:
#     """Backend-controlled numbers + Gemini's text."""
#     by_feature = {f.feature.lower(): f for f in llm.factor_interpretations}
#     factors = []
#     for f in context["shap"]["features"]:
#         item = by_feature.get(f["feature"].lower())
#         factors.append({
#             "feature": f["feature"],
#             "kind": f.get("kind", "dynamic"),
#             "shap_value": f["shap_value"],
#             "direction": f["direction"],
#             "interpretation": item.interpretation if item else "",
#             "timeline_note": item.timeline_note if item else "",
#             "hourly": f.get("hourly", []),
#         })

#     refs_used = [r for r in context["clinical_references"] if r["id"] in set(llm.references_used)]
#     missing = list(dict.fromkeys(context["missing_information"] + llm.missing_information))

#     return {
#         "patient_id": context["patient"]["patient_code"],
#         "report_title": "Sepsis Risk Assessment Report",
#         "generated_at": datetime.now(timezone.utc).isoformat(),
#         "prediction_summary": context["prediction"],
#         "risk_interpretation": {
#             "summary": llm.risk_summary,
#             "risk_trajectory": context["risk_trend"]["trajectory"],
#             "confidence_limitations": llm.confidence_limitations,
#         },
#         "risk_trend": context["risk_trend"],
#         "shap_overview": llm.shap_overview,
#         "shap_meta": {
#             "baseline_probability": context["shap"].get("baseline_probability"),
#             "shap_total": context["shap"].get("shap_total"),
#         },
#         "key_contributing_factors": factors,
#         "patient_history_analysis": llm.patient_history_analysis,
#         "clinical_attention_areas": llm.clinical_attention_areas,
#         "clinical_references": refs_used,
#         "missing_information": missing,
#         "recommendations_for_clinician_review": llm.recommendations_for_clinician_review,
#         "disclaimer": DISCLAIMER,
#     }


# def generate_report(db, patient_id: int, prediction_id: int | None = None) -> AIReport:
#     context = build_context(db, patient_id, prediction_id)     # raises LookupError if there is no data
#     pred = context["prediction"]

#     llm, feedback = None, []
#     for attempt in range(1, settings.gemini_max_retries + 2):
#         try:
#             candidate = generate_llm_report(build_user_prompt(context, feedback))
#             feedback = validate_grounding(candidate, context)
#             if not feedback:
#                 llm = candidate
#                 break
#             log.warning("Report attempt %d rejected: %s", attempt, feedback)
#         except GeminiConfigError as exc:
#             feedback = [str(exc)]
#             log.error("Gemini configuration problem: %s", exc)
#             break                                              # retrying cannot fix a key or model problem
#         except Exception as exc:
#             feedback = [f"Generation error: {exc}"]
#             log.exception("Report attempt %d failed", attempt)

#     if llm is None:
#         report = AIReport(
#             patient_id=patient_id, prediction_id=pred["prediction_id"], report_type="sepsis_risk",
#             status="failed", error_message="; ".join(feedback)[:2000],
#             model_version=pred["model_version"], gemini_model=settings.gemini_model,
#         )
#         db.add(report)
#         db.commit()
#         db.refresh(report)
#         return report

#     final = FinalReport.model_validate(_assemble_final(context, llm)).model_dump()
#     report = AIReport(
#         patient_id=patient_id, prediction_id=pred["prediction_id"], report_type="sepsis_risk",
#         status="completed", risk_summary=llm.risk_summary, report_json=final,
#         model_version=pred["model_version"], gemini_model=settings.gemini_model,
#     )
#     db.add(report)
#     db.commit()
#     db.refresh(report)
#     return report



import logging
from datetime import datetime, timezone

from app.agent.context_builder import build_context
from app.agent.gemini_client import GeminiConfigError, GeminiUnavailableError, generate_llm_report
from app.agent.prompts import build_user_prompt
from app.agent.report_schema import FinalReport
from app.agent.report_validator import validate_grounding
from app.config import settings
from app.models import AIReport

log = logging.getLogger(__name__)

DISCLAIMER = "AI-generated decision support report. Clinical review required."


def _assemble_final(context: dict, llm) -> dict:
    """Backend-controlled numbers + Gemini's text."""
    by_feature = {f.feature.lower(): f for f in llm.factor_interpretations}
    factors = []
    for f in context["shap"]["features"]:
        item = by_feature.get(f["feature"].lower())
        factors.append({
            "feature": f["feature"],
            "kind": f.get("kind", "dynamic"),
            "shap_value": f["shap_value"],
            "direction": f["direction"],
            "interpretation": item.interpretation if item else "",
            "timeline_note": item.timeline_note if item else "",
            "hourly": f.get("hourly", []),
        })

    refs_used = [r for r in context["clinical_references"] if r["id"] in set(llm.references_used)]
    missing = list(dict.fromkeys(context["missing_information"] + llm.missing_information))

    return {
        "patient_id": context["patient"]["patient_code"],
        "report_title": "Sepsis Risk Assessment Report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "prediction_summary": context["prediction"],
        "risk_interpretation": {
            "summary": llm.risk_summary,
            "risk_trajectory": context["risk_trend"]["trajectory"],
            "confidence_limitations": llm.confidence_limitations,
        },
        "risk_trend": context["risk_trend"],
        "shap_overview": llm.shap_overview,
        "shap_meta": {
            "baseline_probability": context["shap"].get("baseline_probability"),
            "shap_total": context["shap"].get("shap_total"),
        },
        "key_contributing_factors": factors,
        "patient_history_analysis": llm.patient_history_analysis,
        "clinical_attention_areas": llm.clinical_attention_areas,
        "clinical_references": refs_used,
        "missing_information": missing,
        "recommendations_for_clinician_review": llm.recommendations_for_clinician_review,
        "disclaimer": DISCLAIMER,
    }


def generate_report(db, patient_id: int, prediction_id: int | None = None) -> AIReport:
    context = build_context(db, patient_id, prediction_id)     # raises LookupError if there is no data
    pred = context["prediction"]

    llm, feedback = None, []
    for attempt in range(1, settings.gemini_max_retries + 2):
        try:
            candidate = generate_llm_report(build_user_prompt(context, feedback))
            feedback = validate_grounding(candidate, context)
            if not feedback:
                llm = candidate
                break
            log.warning("Report attempt %d rejected: %s", attempt, feedback)
        except (GeminiConfigError, GeminiUnavailableError):
            raise                                              # not a bad report: do not store a failed row
        except Exception as exc:
            feedback = [f"Generation error: {exc}"]
            log.exception("Report attempt %d failed", attempt)

    if llm is None:
        report = AIReport(
            patient_id=patient_id, prediction_id=pred["prediction_id"], report_type="sepsis_risk",
            status="failed", error_message="; ".join(feedback)[:2000],
            model_version=pred["model_version"], gemini_model=settings.gemini_model,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return report

    final = FinalReport.model_validate(_assemble_final(context, llm)).model_dump()
    report = AIReport(
        patient_id=patient_id, prediction_id=pred["prediction_id"], report_type="sepsis_risk",
        status="completed", risk_summary=llm.risk_summary, report_json=final,
        model_version=pred["model_version"], gemini_model=settings.gemini_model,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report