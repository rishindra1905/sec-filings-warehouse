"""Settings for the pipeline, read from environment variables.

Everything that changes between a laptop run and a cloud run lives here,
so the rest of the code never touches os.environ directly.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    # SEC asks automated clients to identify themselves in the User-Agent
    # header with a contact address, and to stay under 10 requests per second.
    sec_user_agent: str
    sec_max_requests_per_second: float

    # "live" calls SEC EDGAR. "fixtures" reads the sample files in tests/fixtures,
    # so the whole pipeline can run offline (tests, CI, demos).
    source_mode: str
    fixtures_dir: Path
    watchlist_path: Path

    # Where raw data lands: "duckdb" (a local file, free) or "bigquery".
    warehouse: str
    duckdb_path: Path
    gcp_project: str | None
    bq_raw_dataset: str
    bq_location: str

    # Days re-read on every run on top of the watermark. The overlap catches
    # late filings; staging de-duplicates whatever is loaded twice.
    lookback_days: int

    # 8-K classifier: "keywords" (free baseline) or "claude" (Anthropic API, paid).
    classifier: str
    claude_model: str
    classify_max_chars: int
    classify_batch_limit: int


def get_settings() -> Settings:
    env = os.getenv
    return Settings(
        sec_user_agent=env("SEC_USER_AGENT", ""),
        sec_max_requests_per_second=float(env("SEC_MAX_RPS", "5")),
        source_mode=env("SEC_SOURCE_MODE", "live"),
        fixtures_dir=Path(env("SEC_FIXTURES_DIR", str(REPO_ROOT / "tests" / "fixtures"))),
        watchlist_path=Path(env("SEC_WATCHLIST", str(REPO_ROOT / "config" / "watchlist.csv"))),
        warehouse=env("WAREHOUSE", "duckdb"),
        duckdb_path=Path(env("DUCKDB_PATH", str(REPO_ROOT / "warehouse.duckdb"))),
        gcp_project=env("GCP_PROJECT"),
        bq_raw_dataset=env("BQ_RAW_DATASET", "sec_raw"),
        bq_location=env("BQ_LOCATION", "US"),
        lookback_days=int(env("SEC_LOOKBACK_DAYS", "3")),
        classifier=env("CLASSIFIER", "keywords"),
        claude_model=env("CLAUDE_MODEL", "claude-opus-5-5"),
        classify_max_chars=int(env("CLASSIFY_MAX_CHARS", "12000")),
        classify_batch_limit=int(env("CLASSIFY_BATCH_LIMIT", "50")),
    )
