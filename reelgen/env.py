"""Tiny .env loader (no extra packages). Secrets live only in the local .env file."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get(name, default=None, required=False):
    load()
    v = os.environ.get(name, default)
    if required and not v:
        raise SystemExit(f"Missing {name} in your .env file.")
    return v


def set_value(name, value):
    """Write or update one line in .env (used by setup helpers so you never paste secrets in chat)."""
    p = os.path.join(ROOT, ".env")
    lines = open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []
    for i, l in enumerate(lines):
        if l.startswith(name + "="):
            lines[i] = f"{name}={value}"
            break
    else:
        lines.append(f"{name}={value}")
    open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
