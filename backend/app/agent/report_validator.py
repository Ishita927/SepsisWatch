# """Pydantic validation + evidence-grounding checks.

# validate_llm_report(raw_json, context) -> (LLMReport | None, issues)
# An empty issue list means: valid AND grounded. Anything else triggers a retry.
# """
# import re

# from pydantic import ValidationError

# from app.schemas.report_schema import EvidencedStatement, LLMReport

# PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
# DEC_RE = re.compile(r"\b0\.\d+\b")

# # Rules 10/11 of the system prompt: no medication, dosing or treatment decisions.
# FORBIDDEN = [
#     (re.compile(r"\b(administer\w*|prescrib\w*|prescription)\b", re.I), "medication/prescribing language"),
#     (re.compile(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml|units?)\b", re.I), "a dose or volume"),
#     (re.compile(r"\b(?:start|begin|initiate|commence)\w*\s+(?:[\w-]+\s+){0,2}"
#                 r"(?:antibiotics?|antimicrobials?|vasopressors?|fluids?|resuscitation)\b", re.I),
#      "a treatment instruction"),
# ]
# # Rule 9: no autonomous diagnosis (ignored when negated, e.g. "does not confirm sepsis")
# DIAGNOSIS = re.compile(r"\b(?:has|have|developed|diagnosed with|confirmed)\s+sepsis\b|\bis\s+septic\b", re.I)
# NEGATIONS = ("not ", "n't", "cannot", "no ", "never", "without", "neither", "nor ")


# def _negated(text: str, start: int) -> bool:
#     before = text[max(0, start - 30):start].lower()
#     return any(n in before for n in NEGATIONS)


# def _statements(r: LLMReport):
#     return r.key_findings + r.clinical_attention_areas + r.recommendations_for_clinician_review


# def _all_text(r: LLMReport) -> list[str]:
#     t = [r.risk_interpretation.summary, r.patient_history_analysis]
#     t += r.risk_interpretation.confidence_limitations + r.missing_information
#     t += [s.statement for s in _statements(r)]
#     t += [f.interpretation for f in r.key_contributing_factors]
#     return t


# def _allowed_numbers(ctx: dict) -> tuple[list[float], list[float]]:
#     """(allowed percent-unit values, allowed raw decimals) taken only from the evidence."""
#     pct, dec = [], []

#     def prob(p):
#         if p is not None:
#             pct.append(float(p) * 100)
#             dec.append(float(p))

#     pred = ctx["prediction"]
#     prob(pred["risk_probability"])
#     prob(pred["threshold"])
#     tr = ctx.get("risk_trend", {})
#     for k in ("start_probability", "end_probability", "min_probability", "max_probability"):
#         prob(tr.get(k))
#     if tr.get("change") is not None:
#         pct.append(abs(tr["change"]) * 100)
#         dec.append(abs(tr["change"]))
#     for h in ctx.get("risk_history", []):
#         prob(h["probability"])
#     for f in ctx.get("shap", {}).get("features", []):
#         dec.append(abs(f["shap_value"]))
#         pct.append(abs(f["shap_value"]) * 100)
#     for v in ctx.get("vital_trends", {}).get("features", {}).values():
#         for k in ("latest", "min", "max"):
#             if v.get(k) is not None:
#                 pct.append(float(v[k]))
#     mc = ctx.get("model_context", {})
#     pct += [mc.get("precision_at_threshold_pct", -1), mc.get("recall_at_threshold_pct", -1)]
#     dec += [mc.get("roc_auc", -1), mc.get("average_precision", -1)]
#     for r in ctx.get("previous_reports", []):
#         prob(r.get("risk_probability"))
#     return pct, dec


# def validate_llm_report(raw: str, ctx: dict) -> tuple[LLMReport | None, list[str]]:
#     # 1. JSON + Pydantic schema
#     try:
#         rep = LLMReport.model_validate_json(raw)
#     except ValidationError as e:
#         errs = [f"schema: {'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()[:6]]
#         return None, errs
#     except ValueError as e:                                  # not JSON at all
#         return None, [f"schema: output is not valid JSON ({str(e)[:120]})"]

#     issues: list[str] = []
#     valid_ids = set(ctx["evidence_index"])
#     shap = ctx.get("shap", {})
#     shap_features = {f["feature"] for f in shap.get("features", [])}
#     ref_ids = {r["reference_id"] for r in ctx.get("clinical_references", [])}

#     # 2. traceability: every statement cites existing evidence
#     for label, items in (("key_findings", rep.key_findings),
#                          ("clinical_attention_areas", rep.clinical_attention_areas),
#                          ("recommendations_for_clinician_review", rep.recommendations_for_clinician_review)):
#         for i, s in enumerate(items):
#             if not s.evidence:
#                 issues.append(f"{label}[{i}] cites no evidence ID")
#             for e in s.evidence:
#                 if e not in valid_ids:
#                     issues.append(f"{label}[{i}] cites unknown evidence ID '{e}'")
#     for f in rep.key_contributing_factors:
#         for e in f.evidence:
#             if e not in valid_ids:
#                 issues.append(f"factor {f.feature} cites unknown evidence ID '{e}'")
#         if not f.evidence:
#             issues.append(f"factor {f.feature} cites no evidence ID")

#     # 3. SHAP factors must be real, supplied features
#     seen = set()
#     for f in rep.key_contributing_factors:
#         if f.feature not in shap_features:
#             issues.append(f"feature '{f.feature}' is not in the supplied SHAP features")
#         if f.feature in seen:
#             issues.append(f"feature '{f.feature}' is listed twice")
#         seen.add(f.feature)
#     if shap.get("available"):
#         need = min(3, len(shap_features))
#         if len(rep.key_contributing_factors) < need:
#             issues.append(f"explain at least {need} supplied SHAP features")
#     elif rep.key_contributing_factors:
#         issues.append("SHAP is not available: key_contributing_factors must be empty")

#     # 4. references must be supplied ones
#     for rid in rep.clinical_reference_ids:
#         if rid not in ref_ids:
#             issues.append(f"clinical_reference_ids contains {rid}, which was not supplied")

#     # 5. trajectory is computed by the server, not by the model
#     expected = ctx["risk_trend"]["label"]
#     if rep.risk_interpretation.risk_trajectory != expected:
#         issues.append(f"risk_trajectory must be '{expected}' (computed from stored predictions)")

#     # 6. required narrative content
#     if not rep.risk_interpretation.summary.strip():
#         issues.append("risk_interpretation.summary is empty")
#     if not rep.patient_history_analysis.strip():
#         issues.append("patient_history_analysis is empty")
#     if not rep.key_findings:
#         issues.append("key_findings is empty")

#     # 7. numbers must come from the evidence
#     pct_ok, dec_ok = _allowed_numbers(ctx)
#     for text in _all_text(rep):
#         for m in PCT_RE.finditer(text):
#             v = float(m.group(1))
#             if not any(abs(v - a) <= 0.6 for a in pct_ok):
#                 issues.append(f"number '{m.group(0)}' does not appear in the evidence")
#         for m in DEC_RE.finditer(text):
#             v = float(m.group(0))
#             if not any(abs(v - a) <= 0.0051 for a in dec_ok):
#                 issues.append(f"number '{m.group(0)}' does not appear in the evidence")

#     # 8. no treatment instructions, no autonomous diagnosis
#     for text in _all_text(rep):
#         for rx, what in FORBIDDEN:
#             if rx.search(text):
#                 issues.append(f"contains {what}: '{text[:80]}'")
#         for m in DIAGNOSIS.finditer(text):
#             if not _negated(text, m.start()):
#                 issues.append(f"states a diagnosis: '{text[:80]}'")

#     return rep, sorted(set(issues))



import re

from app.agent.report_schema import LLMReport

FORBIDDEN = [
    r"\bprescrib", r"\badminister", r"\b(start|give|initiate)\s+(broad[- ]spectrum\s+)?antibiotic",
    r"\bpatient (has|is suffering from) sepsis\b", r"\bpatient is septic\b",
    r"\bconfirm(s|ed)? sepsis\b", r"\bdiagnos(is|ed) (of|with) sepsis\b",
]


def _collect_numbers(x, out):
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        v = abs(float(x))            # text says "0.012" for a SHAP value of -0.012
        out.add(v)
        out.add(v * 100)
    elif isinstance(x, dict):
        for v in x.values():
            _collect_numbers(v, out)
    elif isinstance(x, list):
        for v in x:
            _collect_numbers(v, out)


def _all_text(rep: LLMReport):
    texts = [rep.risk_summary, rep.shap_overview, rep.patient_history_analysis]
    texts += rep.confidence_limitations + rep.clinical_attention_areas
    texts += rep.missing_information + rep.recommendations_for_clinician_review
    for f in rep.factor_interpretations:
        texts += [f.interpretation, f.timeline_note]
    return texts


def validate_grounding(rep: LLMReport, context: dict) -> list[str]:
    errors = []

    supplied = {f["feature"].lower() for f in context["shap"]["features"]}
    covered = {f.feature.lower() for f in rep.factor_interpretations}
    for name in sorted(covered - supplied):
        errors.append(f"Interpreted a feature that was not supplied: {name}")
    missing = sorted(supplied - covered)
    if missing:
        errors.append("Missing an interpretation for supplied features: " + ", ".join(missing))

    allowed_refs = {r["id"] for r in context["clinical_references"]}
    for ref_id in rep.references_used:
        if ref_id not in allowed_refs:
            errors.append(f"Cited a reference that was not supplied: {ref_id}")

    allowed = set()
    _collect_numbers(context, allowed)
    for text in _all_text(rep):
        for m in re.findall(r"\d+\.\d+", text):
            if not any(abs(float(m) - a) < 0.006 for a in allowed):
                errors.append(f"Number {m} does not appear in the evidence")
        for m in re.findall(r"(\d+(?:\.\d+)?)\s*%", text):
            if not any(abs(float(m) - a) < 0.6 for a in allowed):
                errors.append(f"Percentage {m}% does not appear in the evidence")

    for text in _all_text(rep):
        for pattern in FORBIDDEN:
            if re.search(pattern, text, flags=re.IGNORECASE):
                errors.append(f"Forbidden diagnosis/treatment wording matched: {pattern}")

    if not rep.risk_summary.strip():
        errors.append("risk_summary is empty")
    return list(dict.fromkeys(errors))