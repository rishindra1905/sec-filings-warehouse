from datetime import date

from sec_pipeline.edgar_client import pad_cik
from sec_pipeline.extract import company_row, fact_rows, filing_rows


def test_pad_cik():
    assert pad_cik("320193") == "0000320193"
    assert pad_cik(320193) == "0000320193"


def test_company_row(submissions):
    row = company_row(submissions)
    assert row["cik"] == "900001"
    assert row["tickers"] == "HRBV"
    assert row["sic"] == "4213"


def test_filing_rows_unzips_columnar_arrays(submissions):
    rows = filing_rows(submissions, since=None)
    assert len(rows) == len(submissions["filings"]["recent"]["accessionNumber"])
    earnings = next(r for r in rows if r["accession_number"] == "0000900001-26-000019")
    assert earnings["form"] == "8-K"
    assert earnings["items"] == "2.02,9.01"
    assert earnings["filing_date"] == "2026-08-05"


def test_filing_rows_respects_since(submissions):
    rows = filing_rows(submissions, since=date(2026, 9, 1))
    assert rows and all(r["filing_date"] >= "2026-09-01" for r in rows)


def test_fact_rows_keeps_only_tracked_concepts(company_facts):
    rows = fact_rows(company_facts, {("us-gaap", "Assets")}, since=None)
    assert {r["concept"] for r in rows} == {"Assets"}
    assert all(r["period_start"] is None for r in rows)  # balance-sheet facts are instants


def test_fact_rows_since_filter(company_facts):
    concepts = {("us-gaap", "NetIncomeLoss"), ("us-gaap", "Assets")}
    rows = fact_rows(company_facts, concepts, since=date(2026, 6, 1))
    assert rows and all(r["filed_date"] >= "2026-06-01" for r in rows)
