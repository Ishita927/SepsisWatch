from app.config import settings
from app.agent.gemini_client import get_client

r = get_client().models.generate_content(
    model=settings.gemini_model, contents="Reply with the single word: ready")
print(r.text)