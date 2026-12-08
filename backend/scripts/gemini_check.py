"""Smoke test: key + model + structured JSON output, using a tiny schema.
Run from backend/:  python -m scripts.gemini_check"""
from pydantic import BaseModel

from app.agent.gemini_client import GeminiClient


class Ping(BaseModel):
    ok: bool
    message: str


def main():
    llm = GeminiClient()
    print("model:", llm.model)
    raw = llm.generate_json("You reply with JSON only.",
                            'Return ok=true and message="hello from Gemini".', Ping.model_json_schema())
    print("raw :", raw)
    print("parsed:", Ping.model_validate_json(raw))
    print("usage:", llm.last_usage)
    print("\nGemini check passed.")


if __name__ == "__main__":
    main()