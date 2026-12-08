"""Pure, deterministic helpers (no database, no Gemini): easy to unit-test."""
import re

TREND_WINDOW_HOURS = 12        # look back this many hours from the prediction hour
TREND_MIN_POINTS = 3           # fewer stored predictions than this -> insufficient_data
TREND_DELTA = 0.05             # |change| of 5 percentage points; descriptive, not clinically validated


def compute_risk_trend(points: list[dict], current_hour: int, threshold: float) -> dict:
    """points: stored predictions up to and including current_hour,
    as [{'hour': int, 'probability': float}, ...] in any order. Nothing is interpolated."""
    start_hour = current_hour - TREND_WINDOW_HOURS
    window = sorted((p for p in points if start_hour <= p["hour"] <= current_hour),
                    key=lambda p: p["hour"])
    out = {
        "window_hours": TREND_WINDOW_HOURS,
        "n_points": len(window),
        "rule": (f"compare the first and last stored prediction in the last {TREND_WINDOW_HOURS} hours; "
                 f"change >= +{TREND_DELTA:.2f} increasing, <= -{TREND_DELTA:.2f} decreasing, otherwise stable; "
                 f"needs >= {TREND_MIN_POINTS} stored predictions"),
    }
    if len(window) < TREND_MIN_POINTS:
        return {**out, "label": "insufficient_data", "change": None,
                "start_probability": None, "end_probability": None,
                "min_probability": None, "max_probability": None,
                "hours_above_threshold": sum(p["probability"] >= threshold for p in window),
                "missing_hours_in_window": None, "points": window}

    probs = [p["probability"] for p in window]
    change = probs[-1] - probs[0]
    label = "increasing" if change >= TREND_DELTA else "decreasing" if change <= -TREND_DELTA else "stable"
    span = window[-1]["hour"] - window[0]["hour"] + 1
    return {**out, "label": label, "change": round(change, 4),
            "start_hour": window[0]["hour"], "end_hour": window[-1]["hour"],
            "start_probability": probs[0], "end_probability": probs[-1],
            "min_probability": min(probs), "max_probability": max(probs),
            "hours_above_threshold": sum(p >= threshold for p in probs),
            "missing_hours_in_window": span - len(window), "points": window}


# Which words to look for in approved references, per model feature (used for retrieval only).
FEATURE_TERMS = {
    "HR": ["heart rate", "tachycardia"],
    "O2Sat": ["oxygen saturation", "hypoxemia", "hypoxaemia"],
    "Temp": ["temperature", "fever", "hypothermia"],
    "SBP": ["blood pressure", "hypotension"],
    "MAP": ["mean arterial pressure", "hypotension"],
    "DBP": ["blood pressure", "hypotension"],
    "Resp": ["respiratory rate", "tachypnea", "tachypnoea"],
}


def reference_query_terms(shap_features: list[str], trajectory: str) -> list[str]:
    terms = ["sepsis", "early warning", "monitoring"]
    if trajectory in ("increasing", "decreasing"):
        terms.append("trend")
    for f in shap_features:
        base = f.split("_")[0]                   # HR_delta -> HR, HR_missing -> HR
        terms += FEATURE_TERMS.get(base, [])
        if f.endswith("_missing"):
            terms.append("missing data")
    seen, out = set(), []
    for t in terms:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def select_excerpts(text: str, terms: list[str], max_chars: int = 1200, max_paras: int = 3) -> str:
    """Return the paragraphs of an approved reference that best match the terms (verbatim)."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    scored = []
    for i, p in enumerate(paras):
        low = p.lower()
        score = sum(low.count(t.lower()) for t in terms)
        if score:
            scored.append((score, -i, p))
    scored.sort(reverse=True)
    chosen, used = [], 0
    for _, _, p in scored[:max_paras]:
        p = p[: max_chars - used]
        if not p:
            break
        chosen.append(p)
        used += len(p)
        if used >= max_chars:
            break
    return "\n\n".join(chosen)