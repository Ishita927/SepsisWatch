"""Finds the login dependency your project already has, so these routers use YOUR authentication.
If yours lives somewhere else, add one line to CANDIDATES."""
import importlib

CANDIDATES = [
    ("app.dependencies", "get_current_user"),
    ("app.routers.auth", "get_current_user"),
    ("app.utils.security", "get_current_user"),
    ("app.dependencies", "current_user"),
    ("app.dependencies", "get_current_active_user"),
]


def _resolve():
    tried = []
    for module, name in CANDIDATES:
        try:
            fn = getattr(importlib.import_module(module), name)
            if callable(fn):
                return fn
        except Exception as e:
            tried.append(f"{module}.{name} ({type(e).__name__})")
    raise ImportError("Could not find your login dependency. Tried: " + ", ".join(tried) +
                      ". Add the right (module, function) pair to CANDIDATES in app/live/auth.py.")


current_user = _resolve()


def user_id(user) -> int | None:
    """Works whether your dependency returns an ORM object or a dict."""
    uid = getattr(user, "id", None)
    if uid is None and isinstance(user, dict):
        uid = user.get("id")
    return uid