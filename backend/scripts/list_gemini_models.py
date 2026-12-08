"""Shows which Gemini models your API key can use for generateContent.
Run from backend/:  python -m scripts.list_gemini_models"""
from app.config import settings


def main():
    if not settings.gemini_api_key:
        raise SystemExit("GEMINI_API_KEY is not set in .env")
    from google import genai
    client = genai.Client(api_key=settings.gemini_api_key)
    print(f"configured GEMINI_MODEL = {settings.gemini_model}\n")
    names = []
    for m in client.models.list():
        actions = getattr(m, "supported_actions", None) or []
        if "generateContent" in actions and "gemini" in m.name:
            names.append(m.name.replace("models/", ""))
    for n in sorted(names):
        print(("-> " if n == settings.gemini_model else "   ") + n)
    if settings.gemini_model not in names:
        print("\nYour configured model is NOT in this list. Put one of the names above in .env as GEMINI_MODEL.")


if __name__ == "__main__":
    main()