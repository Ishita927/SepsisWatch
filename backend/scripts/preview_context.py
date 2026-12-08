import sys, json
from app.database import SessionLocal
from app.agent.context_builder import build_context

pid = int(sys.argv[1]) if len(sys.argv) > 1 else 1
db = SessionLocal()
try:
    print(json.dumps(build_context(db, pid), indent=2, default=str))
finally:
    db.close()