"""Requests the report from the LLM, validates it, and retries with the validation errors."""
import logging
from datetime import datetime, timezone

from app.agent.prompts import SYSTEM_PROMPT, build_user_prompt
from app.agent.report_validator import validate_llm_report
from app.schemas.report_schema import (
    ContributingFactor, LLMReport, PredictionSummary, Provenance, ReferenceUsed, SepsisReport,
)

log = logging.getLogger("sepsiswatch.report")


class ReportGenerationFailed(Exception):
    def __init__(self, issues: list[str], attempts: int):
        super().__init__("; ".join(issues[:5]))
        self.issues, self.attempts = issues, attempts


def generate_validated_report(llm, context: dict, max_attempts: int) -> tuple[LLMReport, int]:
    schema = LLMReport.model_json_schema()
    issues: list[str] = []
    for attempt in range(1, max_attempts + 1):
        raw = llm.generate_json(SYSTEM_PROMPT, build_user_prompt(context, issues or None), schema)
        report, issues = validate_llm_report(raw, context)
        if not issues:
            return report, attempt
        log.warning("report attempt %s failed validation: %s", attempt, issues[:5])
    raise ReportGenerationFailed(issues, max_attempts)


def assemble_report(context: dict, llm: LLMReport, attempts: int, gemini_model: str, trace: list) -> SepsisReport:
    """Merge the model's wording with facts that come from the database. The prediction,
    threshold and SHAP numbers are copied from the evidence, never from the model's output."""
    pred = context["prediction"]
    shap_by = {f["feature"]: f for f in context["shap"]["features"]}
    refs_by = {r["reference_id"]: r for r in context["clinical_references"]}

    factors = [
        ContributingFactor(
            feature=f.feature, group=shap_by[f.feature]["group"],
            shap_value=shap_by[f.feature]["shap_value"], direction=shap_by[f.feature]["direction"],
            rank=shap_by[f.feature]["rank"], interpretation=f.interpretation, evidence=f.evidence)
        for f in sorted(llm.key_contributing_factors, key=lambda f: shap_by[f.feature]["rank"])
    ]
    refs = [ReferenceUsed(reference_id=i, title=refs_by[i]["title"], source=refs_by[i]["source"],
                          url=refs_by[i]["url"]) for i in dict.fromkeys(llm.clinical_reference_ids)]

    missing, seen = [], set()
    for m in context["missing_information"] + llm.missing_information:
        key = " ".join(m.lower().split())
        if key not in seen:
            seen.add(key)
            missing.append(m)

    return SepsisReport(
        patient_id=context["patient"]["patient_code"],
        generated_at=datetime.now(timezone.utc).isoformat(),
        prediction_summary=PredictionSummary(
            prediction_id=pred["prediction_id"], prediction_hour=pred["hour"],
            risk_probability=pred["risk_probability"], threshold=pred["threshold"],
            predicted_label=pred["predicted_label"], above_threshold=pred["above_threshold"],
            model_version=pred["model_version"]),
        key_findings=llm.key_findings,
        risk_interpretation=llm.risk_interpretation,
        key_contributing_factors=factors,
        patient_history_analysis=llm.patient_history_analysis,
        clinical_attention_areas=llm.clinical_attention_areas,
        clinical_references=refs,
        missing_information=missing,
        recommendations_for_clinician_review=llm.recommendations_for_clinician_review,
        provenance=Provenance(
            model_version=pred["model_version"], gemini_model=gemini_model, attempts=attempts,
            shap_source="stored SHAP explanation" if context["shap"]["available"] else "not available",
            tool_trace=trace, evidence_index=context["evidence_index"]),
    )