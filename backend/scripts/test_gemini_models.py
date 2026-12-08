import sys
import time

from google.genai import errors as genai_errors

from app.agent.gemini_client import get_client
from app.config import settings

names = sys.argv[1:] or [settings.gemini_model] + settings.gemini_fallback_models.split(",")
for m in [n.strip() for n in names if n.strip()]:
    start = time.time()
    try:
        r = get_client().models.generate_content(model=m, contents="Reply with the single word: ready")
        print(f"{m:42s} OK     {time.time() - start:4.1f}s  {(r.text or '').strip()[:20]}")
    except genai_errors.APIError as e:
        print(f"{m:42s} FAILED {getattr(e, 'code', '?')} {getattr(e, 'status', '')}")