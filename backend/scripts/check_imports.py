"""Finds every broken `from app... import name` in the project in ONE run,
and any function/class defined twice in one file (code pasted twice).
Run from backend/:  python -m scripts.check_imports"""
import ast
import importlib
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def main() -> int:
    problems, cache = [], {}

    def load(mod: str):
        if mod not in cache:
            try:
                cache[mod] = importlib.import_module(mod)
            except Exception as e:                      # the module itself cannot be imported
                cache[mod] = e
        return cache[mod]

    for path in sorted(APP.rglob("*.py")):
        rel = path.relative_to(APP.parent)
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(rel))
        seen_defs = {}
        for top in tree.body:                          # catches code pasted twice into one file
            if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if top.name in seen_defs:
                    problems.append(f"{rel}:{top.lineno}  '{top.name}' is defined twice "
                                    f"(first at line {seen_defs[top.name]}): the file has duplicated code")
                seen_defs[top.name] = top.lineno
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").startswith("app"):
                target = load(node.module)
                if isinstance(target, Exception):
                    problems.append(f"{rel}:{node.lineno}  cannot import module '{node.module}': {target!r}")
                    continue
                for alias in node.names:
                    if alias.name == "*" or hasattr(target, alias.name):
                        continue
                    sub = load(f"{node.module}.{alias.name}")      # `from app.agent import tools`
                    if isinstance(sub, Exception):
                        problems.append(f"{rel}:{node.lineno}  '{alias.name}' does not exist in {node.module}")

    if problems:
        print(f"{len(problems)} problem(s):\n")
        print("\n".join(problems))
        return 1
    print("All app.* imports resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())