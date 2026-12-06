"""Pre-flight check for the SwingPilot AI repository.

Uses only the Python standard library, so it runs before anything is installed.

    python scripts/verify_setup.py
"""

from __future__ import annotations

import re
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
OK, WARN, FAIL = "PASS", "WARN", "FAIL"
results: list[tuple[str, str, str]] = []


def record(status: str, check: str, detail: str = "") -> None:
    results.append((status, check, detail))


def check_python() -> None:
    major, minor = sys.version_info[:2]
    if (major, minor) >= (3, 11):
        record(OK, "Python version", f"{major}.{minor}")
    elif (major, minor) >= (3, 10):
        record(WARN, "Python version", f"{major}.{minor} works; 3.11+ recommended")
    else:
        record(FAIL, "Python version", f"{major}.{minor} is too old (need 3.10+)")


def check_files() -> None:
    required = [
        "backend/app/main.py",
        "backend/requirements.txt",
        "backend/alembic.ini",
        "backend/alembic/env.py",
        "backend/.env.example",
        "frontend/package.json",
        "frontend/vite.config.ts",
        "frontend/src/main.tsx",
        ".gitignore",
        "README.md",
    ]
    missing = [p for p in required if not (ROOT / p).exists()]
    if missing:
        record(FAIL, "Required files", "missing: " + ", ".join(missing))
    else:
        record(OK, "Required files", f"{len(required)} present")


def check_env_parity() -> None:
    """Every setting in config.py should be documented in .env.example."""
    config = (ROOT / "backend/app/core/config.py").read_text(encoding="utf-8")
    declared = set(re.findall(r"^\s{4}([A-Z][A-Z0-9_]+):", config, re.MULTILINE))

    example = (ROOT / "backend/.env.example").read_text(encoding="utf-8")
    documented = set(re.findall(r"^([A-Z][A-Z0-9_]+)=", example, re.MULTILINE))

    undocumented = declared - documented
    if undocumented:
        record(WARN, "Env documentation", "not in .env.example: " + ", ".join(sorted(undocumented)))
    else:
        record(OK, "Env documentation", f"{len(declared)} settings documented")


def check_no_committed_secrets() -> None:
    offenders = [p for p in (ROOT / "backend/.env", ROOT / "frontend/.env.local") if p.exists()]
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    if ".env" not in gitignore:
        record(FAIL, "Secret hygiene", ".env is not in .gitignore")
    elif offenders:
        record(OK, "Secret hygiene", "local .env files exist and are git-ignored")
    else:
        record(OK, "Secret hygiene", ".env files are git-ignored")


def check_database_url() -> None:
    env_file = ROOT / "backend/.env"
    if not env_file.exists():
        record(WARN, "Database", "backend/.env not created yet (API will report not_configured)")
        return

    url = ""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("DATABASE_URL="):
            url = line.split("=", 1)[1].strip()

    if not url:
        record(WARN, "Database", "DATABASE_URL is blank (API will report not_configured)")
        return

    parsed = urlparse(url.replace("postgresql+psycopg://", "postgresql://"))
    host, port = parsed.hostname or "localhost", parsed.port or 5432
    try:
        with socket.create_connection((host, port), timeout=3):
            record(OK, "Database", f"TCP reachable at {host}:{port}")
    except OSError as exc:
        record(FAIL, "Database", f"cannot reach {host}:{port} ({exc})")


def main() -> int:
    check_python()
    check_files()
    check_env_parity()
    check_no_committed_secrets()
    check_database_url()

    width = max(len(c) for _, c, _ in results)
    print("\nSwingPilot AI - setup verification\n" + "-" * (width + 30))
    for status, check, detail in results:
        print(f"[{status}] {check.ljust(width)}  {detail}")
    print()

    failed = sum(1 for s, _, _ in results if s == FAIL)
    if failed:
        print(f"{failed} check(s) failed.\n")
        return 1
    print("No blocking problems found.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
