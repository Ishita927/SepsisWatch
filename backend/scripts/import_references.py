"""Load clinical reference documents from data/clinical_references/*.md and approve them.

Each file looks like this (see _TEMPLATE.md):
    title: Name of the document
    source: Publisher / guideline body
    url: https://...
    document_type: guideline
    ---
    The text of the passages you are allowed to use...

Run from backend/:
    python -m scripts.import_references --list
    python -m scripts.import_references            # import new files (NOT approved yet)
    python -m scripts.import_references --approve 3 --by admin@example.com
Only APPROVED references are ever given to the agent. A qualified person should read the text
against the original source before approving it.
"""
import argparse
from pathlib import Path


def parse_reference(text: str) -> dict:
    head, sep, body = text.partition("\n---")
    if not sep:
        raise ValueError("missing the '---' line that separates the header from the text")
    meta = {}
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip()
    if not meta.get("title"):
        raise ValueError("missing 'title:'")
    body = body.lstrip("-").strip()
    if len(body) < 40:
        raise ValueError("the text body is empty or too short")
    return {"title": meta["title"], "source": meta.get("source"), "url": meta.get("url") or None,
            "document_type": meta.get("document_type"), "content_text": body}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--approve", type=int, metavar="REFERENCE_ID")
    ap.add_argument("--by", help="email of the approving user")
    args = ap.parse_args()

    from sqlalchemy import select
    from app.config import ROOT
    from app.database import SessionLocal
    from app.models import ClinicalReference, User

    folder = ROOT / "data" / "clinical_references"
    with SessionLocal() as db:
        if args.list:
            for r in db.scalars(select(ClinicalReference).order_by(ClinicalReference.id)):
                print(f"#{r.id}  approved={r.approved}  {r.title}  ({r.source})")
            return
        if args.approve:
            ref = db.get(ClinicalReference, args.approve)
            user = db.scalar(select(User).where(User.email == args.by)) if args.by else None
            if ref is None or user is None:
                raise SystemExit("Give a valid --approve ID and --by with an existing user's email.")
            ref.approved, ref.approved_by = True, user.id
            db.commit()
            print(f"approved #{ref.id}: {ref.title}")
            return

        existing = {t for (t,) in db.execute(select(ClinicalReference.title))}
        added = 0
        for path in sorted(Path(folder).glob("*.md")):
            if path.name.startswith("_"):
                continue
            try:
                ref = parse_reference(path.read_text(encoding="utf-8"))
            except ValueError as e:
                print(f"SKIPPED {path.name}: {e}")
                continue
            if ref["title"] in existing:
                print(f"exists  {path.name}")
                continue
            db.add(ClinicalReference(approved=False, **ref))
            added += 1
            print(f"added   {path.name} (not approved yet)")
        db.commit()
        print(f"{added} new reference(s). Next: --list, then --approve <id> --by <email>")


if __name__ == "__main__":
    main()