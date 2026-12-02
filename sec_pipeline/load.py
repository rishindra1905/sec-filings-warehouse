"""The extract-and-load step: watchlist in, new raw rows out.

For each company on the watchlist:
  1. look up the newest filing date we already hold (the watermark)
  2. ask EDGAR for the company's filings and XBRL facts
  3. keep only what was filed on or after (watermark - lookback_days)
  4. append those rows to the raw tables

Running it twice for the same day loads some rows twice; that is expected
and handled downstream (staging keeps one copy per key).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from .config import REPO_ROOT, Settings
from .edgar_client import EdgarClient, FilingSource, FixtureSource
from .extract import company_row, fact_rows, filing_rows, read_csv
from .warehouse import Warehouse, watermarks

log = logging.getLogger(__name__)

CONCEPTS_SEED = REPO_ROOT / "dbt" / "seeds" / "xbrl_concepts.csv"


def get_source(settings: Settings) -> FilingSource:
    if settings.source_mode == "fixtures":
        return FixtureSource(settings.fixtures_dir)
    return EdgarClient(settings.sec_user_agent, settings.sec_max_requests_per_second)


def tracked_concepts() -> set[tuple[str, str]]:
    return {(r["taxonomy"], r["concept"]) for r in read_csv(CONCEPTS_SEED)}


def _since(watermark: date | None, lookback_days: int, start_date: date | None) -> date | None:
    """First filing date to keep. No watermark yet means a backfill from start_date."""
    if watermark is None:
        return start_date
    return watermark - timedelta(days=lookback_days)


def extract_and_load(
    settings: Settings,
    wh: Warehouse,
    run_id: str,
    start_date: date | None = None,
    source: FilingSource | None = None,
) -> dict[str, int]:
    source = source or get_source(settings)
    wh.ensure_raw_tables()
    concepts = tracked_concepts()
    filing_marks = watermarks(wh, "filings", "filing_date")
    fact_marks = watermarks(wh, "company_facts", "filed_date")
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)

    counts = {"companies": 0, "filings": 0, "company_facts": 0, "failed_ciks": 0}
    for entry in read_csv(settings.watchlist_path):
        cik = str(int(entry["cik"]))
        try:
            submissions = source.get_submissions(cik)
            facts = source.get_company_facts(cik)
        except LookupError as exc:
            # One bad CIK should not sink the whole run; it shows up in the counts and logs.
            log.error("Skipping CIK %s: %s", cik, exc)
            counts["failed_ciks"] += 1
            continue

        stamp = {"_loaded_at": loaded_at, "_run_id": run_id}
        company = [company_row(submissions) | stamp]
        filings = [
            r | stamp
            for r in filing_rows(submissions, _since(filing_marks.get(cik), settings.lookback_days, start_date))
        ]
        fact_list = []
        if facts:
            since = _since(fact_marks.get(cik), settings.lookback_days, start_date)
            fact_list = [r | stamp for r in fact_rows(facts, concepts, since)]

        counts["companies"] += wh.append("companies", company)
        counts["filings"] += wh.append("filings", filings)
        counts["company_facts"] += wh.append("company_facts", fact_list)
        log.info("CIK %s: %d filings, %d facts", cik, len(filings), len(fact_list))

    log.info("Run %s loaded %s", run_id, counts)
    return counts
