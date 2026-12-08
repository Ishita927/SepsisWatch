# from typing import Literal

# from pydantic import BaseModel, Field

# Trajectory = Literal["increasing", "decreasing", "stable", "insufficient_data"]

# DISCLAIMER = "AI-generated decision support report. Clinical review required."


# # ---------- 1. What Gemini is allowed to write (its JSON schema) ----------
# # Prediction values, thresholds, SHAP numbers and reference titles are NOT here:
# # the server fills them in from the database, so Gemini cannot change them.

# class EvidencedStatement(BaseModel):
#     statement: str
#     evidence: list[str] = Field(description="Evidence IDs from evidence_index, e.g. ['E-PRED','E-TREND']")


# class FactorInterpretation(BaseModel):
#     feature: str = Field(description="Exact feature name from shap.features")
#     interpretation: str
#     evidence: list[str]


# class RiskInterpretation(BaseModel):
#     summary: str
#     risk_trajectory: Trajectory
#     confidence_limitations: list[str]


# class LLMReport(BaseModel):
#     key_findings: list[EvidencedStatement]
#     risk_interpretation: RiskInterpretation
#     key_contributing_factors: list[FactorInterpretation]
#     patient_history_analysis: str
#     clinical_attention_areas: list[EvidencedStatement]
#     clinical_reference_ids: list[int] = Field(description="reference_id values from clinical_references that were actually used")
#     missing_information: list[str]
#     recommendations_for_clinician_review: list[EvidencedStatement]


# # ---------- 2. The final report returned by the API and stored in PostgreSQL ----------

# class PredictionSummary(BaseModel):
#     prediction_id: int
#     prediction_hour: int
#     risk_probability: float
#     threshold: float
#     predicted_label: int
#     above_threshold: bool
#     model_version: str


# class ContributingFactor(BaseModel):
#     feature: str
#     group: str | None = None
#     shap_value: float
#     direction: str
#     rank: int
#     interpretation: str
#     evidence: list[str]


# class ReferenceUsed(BaseModel):
#     reference_id: int
#     title: str
#     source: str | None = None
#     url: str | None = None


# class Provenance(BaseModel):
#     model_version: str
#     gemini_model: str
#     attempts: int
#     shap_source: str
#     tool_trace: list[dict]
#     evidence_index: dict[str, str]


# class SepsisReport(BaseModel):
#     patient_id: str
#     report_title: str = "Sepsis Risk Assessment Report"
#     generated_at: str
#     prediction_summary: PredictionSummary
#     key_findings: list[EvidencedStatement]
#     risk_interpretation: RiskInterpretation
#     key_contributing_factors: list[ContributingFactor]
#     patient_history_analysis: str
#     clinical_attention_areas: list[EvidencedStatement]
#     clinical_references: list[ReferenceUsed]
#     missing_information: list[str]
#     recommendations_for_clinician_review: list[EvidencedStatement]
#     disclaimer: str = DISCLAIMER
#     provenance: Provenance


# # ---------- 3. API request body ----------

# class GenerateReportRequest(BaseModel):
#     patient_id: int | None = Field(None, description="internal patients.id")
#     dataset_patient_id: int | None = Field(None, description="original dataset Patient_ID")
#     prediction_hour: int
#     regenerate: bool = False



from typing import Literal

from pydantic import BaseModel, Field

Trajectory = Literal["increasing", "decreasing", "stable", "insufficient_data"]

DISCLAIMER = "AI-generated decision support report. Clinical review required."


# ---------- 1. What Gemini is allowed to write (its JSON schema) ----------
# Prediction values, thresholds, SHAP numbers and reference titles are NOT here:
# the server fills them in from the database, so Gemini cannot change them.

class EvidencedStatement(BaseModel):
    statement: str
    evidence: list[str] = Field(description="Evidence IDs from evidence_index, e.g. ['E-PRED','E-TREND']")


class FactorInterpretation(BaseModel):
    feature: str = Field(description="Exact feature name from shap.features")
    interpretation: str
    evidence: list[str]


class RiskInterpretation(BaseModel):
    summary: str
    risk_trajectory: Trajectory
    confidence_limitations: list[str]


class LLMReport(BaseModel):
    key_findings: list[EvidencedStatement]
    risk_interpretation: RiskInterpretation
    key_contributing_factors: list[FactorInterpretation]
    patient_history_analysis: str
    clinical_attention_areas: list[EvidencedStatement]
    clinical_reference_ids: list[int] = Field(description="reference_id values from clinical_references that were actually used")
    missing_information: list[str]
    recommendations_for_clinician_review: list[EvidencedStatement]


# ---------- 2. The final report returned by the API and stored in PostgreSQL ----------

class PredictionSummary(BaseModel):
    prediction_id: int
    prediction_hour: int
    risk_probability: float
    threshold: float
    predicted_label: int
    above_threshold: bool
    model_version: str


class ContributingFactor(BaseModel):
    feature: str
    group: str | None = None
    shap_value: float
    direction: str
    rank: int
    interpretation: str
    evidence: list[str]


class ReferenceUsed(BaseModel):
    reference_id: int
    title: str
    source: str | None = None
    url: str | None = None


class Provenance(BaseModel):
    model_version: str
    gemini_model: str
    attempts: int
    shap_source: str
    tool_trace: list[dict]
    evidence_index: dict[str, str]


class SepsisReport(BaseModel):
    patient_id: str
    report_title: str = "Sepsis Risk Assessment Report"
    generated_at: str
    prediction_summary: PredictionSummary
    key_findings: list[EvidencedStatement]
    risk_interpretation: RiskInterpretation
    key_contributing_factors: list[ContributingFactor]
    patient_history_analysis: str
    clinical_attention_areas: list[EvidencedStatement]
    clinical_references: list[ReferenceUsed]
    missing_information: list[str]
    recommendations_for_clinician_review: list[EvidencedStatement]
    disclaimer: str = DISCLAIMER
    provenance: Provenance


# ---------- 3. API request body ----------

class GenerateReportRequest(BaseModel):
    patient_id: int | None = Field(None, description="internal patients.id")
    dataset_patient_id: int | None = Field(None, description="original dataset Patient_ID")
    prediction_hour: int
    regenerate: bool = False