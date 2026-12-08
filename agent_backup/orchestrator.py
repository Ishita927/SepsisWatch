# # # import logging
# # # from datetime import datetime, timezone

# # # from app.config import settings
# # # from app.models import AIReport, Patient
# # # from app.agent.context_builder import build_context
# # # from app.agent.prompts import build_user_prompt
# # # from app.agent.gemini_client import generate_llm_report
# # # from app.agent.report_schema import FinalReport
# # # from app.agent.report_validator import validate_grounding

# # # log = logging.getLogger(__name__)

# # # DISCLAIMER = "AI-generated decision support report. Clinical review required."


# # # def _assemble_final(context, llm) -> dict:
# # #     """Backend-controlled numbers + Gemini's text."""
# # #     interp = {f.feature.lower(): f.interpretation for f in llm.factor_interpretations}
# # #     factors = [{
# # #         "feature": f["feature"],
# # #         "shap_value": f["shap_value"],
# # #         "direction": f["direction"],
# # #         "interpretation": interp.get(f["feature"].lower(), ""),
# # #     } for f in context["shap"]["features"]]

# # #     refs_used = [r for r in context["clinical_references"] if r["id"] in set(llm.references_used)]
# # #     missing = list(dict.fromkeys(context["missing_information"] + llm.missing_information))

# # #     return {
# # #         "patient_id": context["patient"]["patient_code"],
# # #         "report_title": "Sepsis Risk Assessment Report",
# # #         "generated_at": datetime.now(timezone.utc).isoformat(),
# # #         "prediction_summary": context["prediction"],
# # #         "risk_interpretation": {
# # #             "summary": llm.risk_summary,
# # #             "risk_trajectory": context["risk_trend"]["trajectory"],  # from Python
# # #             "confidence_limitations": llm.confidence_limitations,
# # #         },
# # #         "key_contributing_factors": factors,
# # #         "patient_history_analysis": llm.patient_history_analysis,
# # #         "clinical_attention_areas": llm.clinical_attention_areas,
# # #         "clinical_references": refs_used,
# # #         "missing_information": missing,
# # #         "recommendations_for_clinician_review": llm.recommendations_for_clinician_review,
# # #         "disclaimer": DISCLAIMER,
# # #     }


# # # def generate_report(db, patient_id: int, prediction_id: int | None = None) -> AIReport:
# # #     # Steps 1-2: orchestrator calls every tool through the context builder
# # #     context = build_context(db, patient_id, prediction_id)      # raises LookupError
# # #     pred = context["prediction"]

# # #     # Steps 3-6: Gemini -> Pydantic -> grounding check, with retries
# # #     llm, feedback = None, []
# # #     for attempt in range(1, settings.gemini_max_retries + 2):
# # #         try:
# # #             candidate = generate_llm_report(build_user_prompt(context, feedback))
# # #             feedback = validate_grounding(candidate, context)
# # #             if not feedback:
# # #                 llm = candidate
# # #                 break
# # #             log.warning("Attempt %d rejected: %s", attempt, feedback)
# # #         except Exception as exc:
# # #             feedback = [f"Generation error: {exc}"]
# # #             log.exception("Attempt %d failed", attempt)

# # #     # Step 7a: invalid -> mark generation failed
# # #     if llm is None:
# # #         report = AIReport(patient_id=patient_id, prediction_id=pred["prediction_id"],
# # #                           report_type="sepsis_risk", status="failed",
# # #                           error_message="; ".join(feedback)[:2000],
# # #                           model_version=pred["model_version"],
# # #                           gemini_model=settings.gemini_model)
# # #         db.add(report); db.commit(); db.refresh(report)
# # #         return report

# # #     # Step 7b: valid -> build the final report, validate once more, save
# # #     final = FinalReport.model_validate(_assemble_final(context, llm)).model_dump()
# # #     report = AIReport(patient_id=patient_id, prediction_id=pred["prediction_id"],
# # #                       report_type="sepsis_risk", status="completed",
# # #                       risk_summary=llm.risk_summary, report_json=final,
# # #                       model_version=pred["model_version"],
# # #                       gemini_model=settings.gemini_model)
# # #     db.add(report); db.commit(); db.refresh(report)
# # #     return report


# # """The single orchestrator. Flow (matches the project diagram):

# #  prediction -> tools (prediction, SHAP, history, trend, vitals, references, previous reports)
# #  -> evidence context builder -> Gemini -> structured JSON -> Pydantic + grounding validation
# #  -> valid? yes: save report in PostgreSQL | no: retry, then mark generation failed
# # """
# # import logging

# # from fastapi import HTTPException
# # from sqlalchemy import select
# # from sqlalchemy.orm import Session

# # from app.agent.context_builder import build_context
# # from app.agent.gemini_client import GeminiClient, GeminiError, GeminiNotConfigured
# # from app.agent.report_generator import ReportGenerationFailed, assemble_report, generate_validated_report
# # from app.agent.report_tools import AgentTools
# # from app.config import settings
# # from app.models import AIReport, AuditLog, ModelVersion, Prediction, report_references

# # log = logging.getLogger("sepsiswatch.orchestrator")


# # def active_model(db: Session) -> ModelVersion:
# #     mv = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)).order_by(ModelVersion.id.desc()).limit(1))
# #     if mv is None:
# #         raise HTTPException(503, "No active model version in the database.")
# #     return mv


# # def response_for(row: AIReport, cached: bool) -> dict:
# #     return {
# #         "report_id": row.id, "status": row.status, "cached": cached,
# #         "patient_id": row.patient_id, "prediction_id": row.prediction_id,
# #         "created_at": row.created_at.isoformat() if row.created_at else None,
# #         "attempts": row.attempts, "report": row.report_json,
# #     }


# # def _make_llm():
# #     try:
# #         return GeminiClient()
# #     except GeminiNotConfigured as e:
# #         raise HTTPException(503, f"{e}. Add your Google AI Studio key to .env and restart the backend.")
# #     except ImportError:
# #         raise HTTPException(503, "The google-genai package is not installed. Run: pip install google-genai")


# # def _save_failed(db, patient_id, prediction_id, user_id, mv, model_name, attempts, message, issues) -> AIReport:
# #     row = AIReport(patient_id=patient_id, prediction_id=prediction_id, report_type="risk_report",
# #                    status="failed", error_message=message[:2000], attempts=attempts,
# #                    model_version=mv.version_name, gemini_model=model_name,
# #                    report_json={"issues": issues}, created_by=user_id)
# #     db.add(row)
# #     db.add(AuditLog(user_id=user_id, action="generate_report_failed", entity_type="prediction",
# #                     entity_id=prediction_id, details={"attempts": attempts, "message": message[:300]}))
# #     db.commit()
# #     db.refresh(row)
# #     return row


# # def generate_report(db: Session, user_id: int | None, patient_id: int, prediction_hour: int,
# #                     regenerate: bool = False, llm=None) -> dict:
# #     mv = active_model(db)
# #     pred = db.scalar(select(Prediction).where(
# #         Prediction.patient_id == patient_id, Prediction.prediction_hour == prediction_hour,
# #         Prediction.model_version_id == mv.id))
# #     if pred is None:
# #         raise HTTPException(404, "No stored prediction for this patient and hour.")

# #     if not regenerate:                                   # on-demand only; reuse to save API cost
# #         existing = db.scalar(select(AIReport).where(
# #             AIReport.prediction_id == pred.id, AIReport.status == "completed")
# #             .order_by(AIReport.id.desc()).limit(1))
# #         if existing is not None:
# #             return response_for(existing, cached=True)

# #     llm = llm or _make_llm()
# #     trace: list[dict] = []
# #     try:
# #         context = build_context(AgentTools(db, mv), patient_id, prediction_hour, trace)
# #     except LookupError as e:
# #         raise HTTPException(404, str(e))

# #     try:
# #         llm_report, attempts = generate_validated_report(llm, context, settings.gemini_max_attempts)
# #     except ReportGenerationFailed as e:
# #         row = _save_failed(db, patient_id, pred.id, user_id, mv, llm.model, e.attempts,
# #                            "The generated report failed validation: " + str(e), e.issues)
# #         raise HTTPException(502, {"message": "Report generation failed validation. No report was saved "
# #                                              "for display.", "report_id": row.id, "issues": e.issues[:8]})
# #     except GeminiError as e:
# #         row = _save_failed(db, patient_id, pred.id, user_id, mv, llm.model, 0, str(e), [])
# #         raise HTTPException(502, {"message": str(e), "report_id": row.id, "issues": []})

# #     report = assemble_report(context, llm_report, attempts, llm.model, trace)
# #     data = report.model_dump()
# #     row = AIReport(
# #         patient_id=patient_id, prediction_id=pred.id, report_type="risk_report", status="completed",
# #         attempts=attempts, risk_summary=report.risk_interpretation.summary,
# #         key_findings=[s.model_dump() for s in report.key_findings],
# #         risk_trend=report.risk_interpretation.risk_trajectory,
# #         contributing_factors=[f.model_dump() for f in report.key_contributing_factors],
# #         clinical_attention_areas=[s.model_dump() for s in report.clinical_attention_areas],
# #         recommendations_for_review=[s.model_dump() for s in report.recommendations_for_clinician_review],
# #         clinical_references=[r.model_dump() for r in report.clinical_references],
# #         model_version=mv.version_name, gemini_model=llm.model, report_json=data, created_by=user_id)
# #     db.add(row)
# #     db.flush()
# #     if report.clinical_references:
# #         db.execute(report_references.insert(),
# #                    [{"report_id": row.id, "reference_id": r.reference_id} for r in report.clinical_references])
# #     db.add(AuditLog(user_id=user_id, action="generate_report", entity_type="ai_report", entity_id=row.id,
# #                     details={"prediction_id": pred.id, "attempts": attempts}))
# #     db.commit()
# #     db.refresh(row)
# #     return response_for(row, cached=False)


# """The single orchestrator. Flow (matches the project diagram):

#  prediction -> tools (prediction, SHAP, history, trend, vitals, references, previous reports)
#  -> evidence context builder -> Gemini -> structured JSON -> Pydantic + grounding validation
#  -> valid? yes: save report in PostgreSQL | no: retry, then mark generation failed
# """
# import logging

# from fastapi import HTTPException
# from sqlalchemy import select
# from sqlalchemy.orm import Session

# from app.agent.context_builder import build_context
# from app.agent.gemini_client import GeminiClient, GeminiError, GeminiNotConfigured
# from app.agent.report_generator import ReportGenerationFailed, assemble_report, generate_validated_report
# from app.agent.tools import AgentTools
# from app.agent.settings import agent_settings as settings
# from app.models import AIReport, AuditLog, ModelVersion, Prediction, report_references

# log = logging.getLogger("sepsiswatch.orchestrator")


# def active_model(db: Session) -> ModelVersion:
#     mv = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)).order_by(ModelVersion.id.desc()).limit(1))
#     if mv is None:
#         raise HTTPException(503, "No active model version in the database.")
#     return mv


# def response_for(row: AIReport, cached: bool) -> dict:
#     return {
#         "report_id": row.id, "status": row.status, "cached": cached,
#         "patient_id": row.patient_id, "prediction_id": row.prediction_id,
#         "created_at": row.created_at.isoformat() if row.created_at else None,
#         "attempts": row.attempts, "report": row.report_json,
#     }


# def _make_llm():
#     try:
#         return GeminiClient()
#     except GeminiNotConfigured as e:
#         raise HTTPException(503, f"{e}. Add your Google AI Studio key to .env and restart the backend.")
#     except ImportError:
#         raise HTTPException(503, "The google-genai package is not installed. Run: pip install google-genai")


# def _save_failed(db, patient_id, prediction_id, user_id, mv, model_name, attempts, message, issues) -> AIReport:
#     row = AIReport(patient_id=patient_id, prediction_id=prediction_id, report_type="risk_report",
#                    status="failed", error_message=message[:2000], attempts=attempts,
#                    model_version=mv.version_name, gemini_model=model_name,
#                    report_json={"issues": issues}, created_by=user_id)
#     db.add(row)
#     db.add(AuditLog(user_id=user_id, action="generate_report_failed", entity_type="prediction",
#                     entity_id=prediction_id, details={"attempts": attempts, "message": message[:300]}))
#     db.commit()
#     db.refresh(row)
#     return row


# def generate_report(db: Session, user_id: int | None, patient_id: int, prediction_hour: int,
#                     regenerate: bool = False, llm=None) -> dict:
#     mv = active_model(db)
#     pred = db.scalar(select(Prediction).where(
#         Prediction.patient_id == patient_id, Prediction.prediction_hour == prediction_hour,
#         Prediction.model_version_id == mv.id))
#     if pred is None:
#         raise HTTPException(404, "No stored prediction for this patient and hour.")

#     if not regenerate:                                   # on-demand only; reuse to save API cost
#         existing = db.scalar(select(AIReport).where(
#             AIReport.prediction_id == pred.id, AIReport.status == "completed")
#             .order_by(AIReport.id.desc()).limit(1))
#         if existing is not None:
#             return response_for(existing, cached=True)

#     llm = llm or _make_llm()
#     trace: list[dict] = []
#     try:
#         context = build_context(AgentTools(db, mv), patient_id, prediction_hour, trace)
#     except LookupError as e:
#         raise HTTPException(404, str(e))

#     try:
#         llm_report, attempts = generate_validated_report(llm, context, settings.gemini_max_attempts)
#     except ReportGenerationFailed as e:
#         row = _save_failed(db, patient_id, pred.id, user_id, mv, llm.model, e.attempts,
#                            "The generated report failed validation: " + str(e), e.issues)
#         raise HTTPException(502, {"message": "Report generation failed validation. No report was saved "
#                                              "for display.", "report_id": row.id, "issues": e.issues[:8]})
#     except GeminiError as e:
#         row = _save_failed(db, patient_id, pred.id, user_id, mv, llm.model, 0, str(e), [])
#         raise HTTPException(502, {"message": str(e), "report_id": row.id, "issues": []})

#     report = assemble_report(context, llm_report, attempts, llm.model, trace)
#     data = report.model_dump()
#     row = AIReport(
#         patient_id=patient_id, prediction_id=pred.id, report_type="risk_report", status="completed",
#         attempts=attempts, risk_summary=report.risk_interpretation.summary,
#         key_findings=[s.model_dump() for s in report.key_findings],
#         risk_trend=report.risk_interpretation.risk_trajectory,
#         contributing_factors=[f.model_dump() for f in report.key_contributing_factors],
#         clinical_attention_areas=[s.model_dump() for s in report.clinical_attention_areas],
#         recommendations_for_review=[s.model_dump() for s in report.recommendations_for_clinician_review],
#         clinical_references=[r.model_dump() for r in report.clinical_references],
#         model_version=mv.version_name, gemini_model=llm.model, report_json=data, created_by=user_id)
#     db.add(row)
#     db.flush()
#     if report.clinical_references:
#         db.execute(report_references.insert(),
#                    [{"report_id": row.id, "reference_id": r.reference_id} for r in report.clinical_references])
#     db.add(AuditLog(user_id=user_id, action="generate_report", entity_type="ai_report", entity_id=row.id,
#                     details={"prediction_id": pred.id, "attempts": attempts}))
#     db.commit()
#     db.refresh(row)
#     return response_for(row, cached=False)


import logging
from datetime import datetime, timezone

from app.agent.context_builder import build_context
from app.agent.gemini_client import generate_llm_report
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
            "shap_value": f["shap_value"],
            "direction": f["direction"],
            "interpretation": item.interpretation if item else "",
            "timeline_note": item.timeline_note if item else "",
            "hourly": f.get("hourly", []),   # real 24-hour values from the database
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
            "risk_trajectory": context["risk_trend"]["trajectory"],   # computed in Python
            "confidence_limitations": llm.confidence_limitations,
        },
        "risk_trend": context["risk_trend"],
        "shap_overview": llm.shap_overview,
        "key_contributing_factors": factors,
        "patient_history_analysis": llm.patient_history_analysis,
        "clinical_attention_areas": llm.clinical_attention_areas,
        "clinical_references": refs_used,
        "missing_information": missing,
        "recommendations_for_clinician_review": llm.recommendations_for_clinician_review,
        "disclaimer": DISCLAIMER,
    }


def generate_report(db, patient_id: int, prediction_id: int | None = None) -> AIReport:
    # 1. Orchestrator calls every tool through the context builder (raises LookupError if no data)
    context = build_context(db, patient_id, prediction_id)
    pred = context["prediction"]

    # 2. Gemini -> Pydantic -> grounding check, with retries
    llm, feedback = None, []
    for attempt in range(1, settings.gemini_max_retries + 2):
        try:
            candidate = generate_llm_report(build_user_prompt(context, feedback))
            feedback = validate_grounding(candidate, context)
            if not feedback:
                llm = candidate
                break
            log.warning("Report attempt %d rejected: %s", attempt, feedback)
        except Exception as exc:
            feedback = [f"Generation error: {exc}"]
            log.exception("Report attempt %d failed", attempt)

    # 3a. Invalid after all retries -> store a failed report with the reasons
    if llm is None:
        report = AIReport(
            patient_id=patient_id,
            prediction_id=pred["prediction_id"],
            report_type="sepsis_risk",
            status="failed",
            error_message="; ".join(feedback)[:2000],
            model_version=pred["model_version"],
            gemini_model=settings.gemini_model,
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        return report

    # 3b. Valid -> assemble, validate the final shape once more, save
    final = FinalReport.model_validate(_assemble_final(context, llm)).model_dump()
    report = AIReport(
        patient_id=patient_id,
        prediction_id=pred["prediction_id"],
        report_type="sepsis_risk",
        status="completed",
        risk_summary=llm.risk_summary,
        report_json=final,
        model_version=pred["model_version"],
        gemini_model=settings.gemini_model,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report