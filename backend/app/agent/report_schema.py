from pydantic import BaseModel


# ---------- What Gemini writes (text only; it never writes numbers into the saved report) ----------
class FactorInterpretation(BaseModel):
    feature: str
    interpretation: str
    timeline_note: str


class LLMReport(BaseModel):
    risk_summary: str
    shap_overview: str
    confidence_limitations: list[str]
    factor_interpretations: list[FactorInterpretation]
    patient_history_analysis: str
    clinical_attention_areas: list[str]
    missing_information: list[str]
    recommendations_for_clinician_review: list[str]
    references_used: list[str]


# ---------- Final saved report (all numbers come from the backend) ----------
class PredictionSummary(BaseModel):
    prediction_id: int
    prediction_hour: int
    risk_probability: float
    threshold: float
    predicted_label: int
    model_version: str


class RiskInterpretation(BaseModel):
    summary: str
    risk_trajectory: str
    confidence_limitations: list[str]


class Factor(BaseModel):
    feature: str
    kind: str = "dynamic"
    shap_value: float
    direction: str
    interpretation: str
    timeline_note: str = ""
    hourly: list[dict] = []


class FinalReport(BaseModel):
    patient_id: str
    report_title: str
    generated_at: str
    prediction_summary: PredictionSummary
    risk_interpretation: RiskInterpretation
    risk_trend: dict = {}
    shap_overview: str = ""
    shap_meta: dict = {}
    key_contributing_factors: list[Factor]
    patient_history_analysis: str
    clinical_attention_areas: list[str]
    clinical_references: list[dict]
    missing_information: list[str]
    recommendations_for_clinician_review: list[str]
    disclaimer: str