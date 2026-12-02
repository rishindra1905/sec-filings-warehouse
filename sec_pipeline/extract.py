"""Turn EDGAR's JSON into flat rows for the raw tables.

These functions are pure (no network, no database), which makes them easy
to unit test: JSON in, list of dicts out.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _date_or_none(value: str | None) -> str | None:
    return value or None  # EDGAR uses "" for missing dates


def company_row(submissions: dict) -> dict:
    """One row describing the company, from the submissions endpoint."""
    return {
        "cik": str(int(submissions["cik"])),
        "name": submissions.get("name"),
        "tickers": ",".join(submissions.get("tickers") or []),
        "exchanges": ",".join(e for e in (submissions.get("exchanges") or []) if e),
        "sic": submissions.get("sic"),
        "sic_description": submissions.get("sicDescription"),
        "entity_type": submissions.get("entityType"),
        "state_of_incorporation": submissions.get("stateOfIncorporation"),
        "fiscal_year_end": submissions.get("fiscalYearEnd"),
    }


def filing_rows(submissions: dict, since: date | None) -> list[dict]:
    """Filings filed on or after `since` (all of them when since is None).

    EDGAR returns `filings.recent` as parallel arrays (one array per column),
    so we zip them back into one dict per filing.
    """
    cik = str(int(submissions["cik"]))
    recent = submissions["filings"]["recent"]

    def col(name: str, i: int):
        values = recent.get(name) or []
        return values[i] if i < len(values) else None

    rows = []
    for i, accession in enumerate(recent["accessionNumber"]):
        filing_date = recent["filingDate"][i]
        if since is not None and date.fromisoformat(filing_date) < since:
            continue
        rows.append(
            {
                "cik": cik,
                "accession_number": accession,
                "form": recent["form"][i],
                "filing_date": filing_date,
                "report_date": _date_or_none(col("reportDate", i)),
                "acceptance_datetime": col("acceptanceDateTime", i),
                "items": col("items", i) or None,
                "primary_document": col("primaryDocument", i),
                "primary_doc_description": col("primaryDocDescription", i),
                "is_xbrl": bool(col("isXBRL", i)),
                "size_bytes": col("size", i),
            }
        )
    return rows


def fact_rows(company_facts: dict, concepts: set[tuple[str, str]], since: date | None) -> list[dict]:
    """XBRL facts for the concepts we track, filed on or after `since`.

    The companyfacts endpoint returns a company's whole history every time,
    so the `since` filter is what makes this load incremental.
    `concepts` holds (taxonomy, concept) pairs, e.g. ("us-gaap", "Revenues").
    """
    cik = str(int(company_facts["cik"]))
    rows = []
    for taxonomy, by_concept in company_facts.get("facts", {}).items():
        for concept, detail in by_concept.items():
            if (taxonomy, concept) not in concepts:
                continue
            for unit, points in detail.get("units", {}).items():
                for p in points:
                    if since is not None and date.fromisoformat(p["filed"]) < since:
                        continue
                    rows.append(
                        {
                            "cik": cik,
                            "taxonomy": taxonomy,
                            "concept": concept,
                            "unit": unit,
                            "period_start": p.get("start"),  # absent for point-in-time facts (balances)
                            "period_end": p["end"],
                            "value": float(p["val"]),
                            "accession_number": p["accn"],
                            "fiscal_year": p.get("fy"),
                            "fiscal_period": p.get("fp"),
                            "form": p.get("form"),
                            "filed_date": p["filed"],
                            "frame": p.get("frame"),
                        }
                    )
    return rows
