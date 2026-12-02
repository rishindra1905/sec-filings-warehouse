"""One command per common task, on Windows, macOS and Linux alike.

    python run.py setup      create .venv and install everything
    python run.py demo       load the sample data, classify, build and test (no network, no cloud)
    python run.py test       unit tests + lint
    python run.py docs       build dbt docs and open them in the browser
    python run.py live       load real EDGAR data for the watchlist (needs SEC_USER_AGENT)

(Plain Python instead of a Makefile, because `make` is not installed on Windows.)
"""

from __future__ import annotations

import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
BIN = VENV / ("Scripts" if os.name == "nt" else "bin")
PY = BIN / ("python.exe" if os.name == "nt" else "python")
DBT = BIN / ("dbt.exe" if os.name == "nt" else "dbt")


def sh(*cmd, cwd=ROOT, env=None):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, env={**os.environ, **(env or {})}, check=True)


def require_venv():
    if not PY.exists():
        sys.exit("Run `python run.py setup` first.")


def setup():
    if not PY.exists():
        venv.create(VENV, with_pip=True)
    sh(PY, "-m", "pip", "install", "--upgrade", "pip")
    sh(PY, "-m", "pip", "install", "-r", "requirements-dev.txt")


def demo():
    require_venv()
    fixtures = {
        "SEC_SOURCE_MODE": "fixtures",
        "SEC_WATCHLIST": str(ROOT / "tests" / "fixtures" / "watchlist.csv"),
        "DUCKDB_PATH": str(ROOT / "demo.duckdb"),
    }
    (ROOT / "demo.duckdb").unlink(missing_ok=True)
    sh(PY, "-m", "sec_pipeline", "extract-load", env=fixtures)
    sh(PY, "-m", "sec_pipeline", "classify", env=fixtures)
    sh(DBT, "build", "--profiles-dir", ".", cwd=ROOT / "dbt", env=fixtures)
    sh(PY, "scripts/show_results.py", str(ROOT / "demo.duckdb"))


def test():
    require_venv()
    sh(PY, "-m", "ruff", "check", ".")
    sh(PY, "-m", "pytest", "-q")


def docs():
    require_venv()
    env = {"DUCKDB_PATH": str(ROOT / "demo.duckdb")}
    sh(DBT, "docs", "generate", "--profiles-dir", ".", cwd=ROOT / "dbt", env=env)
    sh(DBT, "docs", "serve", "--profiles-dir", ".", cwd=ROOT / "dbt", env=env)


def live():
    require_venv()
    if "@" not in os.environ.get("SEC_USER_AGENT", ""):
        sys.exit("Set SEC_USER_AGENT to 'your-app-name your-email@example.com' first (SEC requires it).")
    sh(PY, "-m", "sec_pipeline", "extract-load", "--start-date", "2026-01-01")
    sh(PY, "-m", "sec_pipeline", "classify")
    sh(DBT, "build", "--profiles-dir", ".", cwd=ROOT / "dbt")
    sh(PY, "scripts/show_results.py", str(ROOT / "warehouse.duckdb"))


TASKS = {"setup": setup, "demo": demo, "test": test, "docs": docs, "live": live}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in TASKS:
        sys.exit(__doc__)
    TASKS[sys.argv[1]]()
