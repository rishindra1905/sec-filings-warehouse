"""Column lists for the raw tables, written once and used by both warehouses.

The raw layer is append-only: every load adds rows with `_loaded_at` and
`_run_id`. Nothing is updated in place. dbt staging models pick the latest
copy of each record, so re-running a day is always safe (idempotent).
"""

from __future__ import annotations

# Generic types, mapped to DuckDB and BigQuery types below.
RAW_TABLES: dict[str, list[tuple[str, str]]] = {
    "companies": [
        ("cik", "string"),
        ("name", "string"),
        ("tickers", "string"),
        ("exchanges", "string"),
        ("sic", "string"),
        ("sic_description", "string"),
        ("entity_type", "string"),
        ("state_of_incorporation", "string"),
        ("fiscal_year_end", "string"),
        ("_loaded_at", "timestamp"),
        ("_run_id", "string"),
    ],
    "filings": [
        ("cik", "string"),
        ("accession_number", "string"),
        ("form", "string"),
        ("filing_date", "date"),
        ("report_date", "date"),
        ("acceptance_datetime", "string"),
        ("items", "string"),
        ("primary_document", "string"),
        ("primary_doc_description", "string"),
        ("is_xbrl", "boolean"),
        ("size_bytes", "integer"),
        ("_loaded_at", "timestamp"),
        ("_run_id", "string"),
    ],
    "company_facts": [
        ("cik", "string"),
        ("taxonomy", "string"),
        ("concept", "string"),
        ("unit", "string"),
        ("period_start", "date"),
        ("period_end", "date"),
        ("value", "float"),
        ("accession_number", "string"),
        ("fiscal_year", "integer"),
        ("fiscal_period", "string"),
        ("form", "string"),
        ("filed_date", "date"),
        ("frame", "string"),
        ("_loaded_at", "timestamp"),
        ("_run_id", "string"),
    ],
    "classifications_8k": [
        ("cik", "string"),
        ("accession_number", "string"),
        ("classifier", "string"),
        ("model", "string"),
        ("predicted_categories", "string"),
        ("summary", "string"),
        ("input_chars", "integer"),
        ("input_tokens", "integer"),
        ("output_tokens", "integer"),
        ("latency_ms", "integer"),
        ("status", "string"),
        ("_loaded_at", "timestamp"),
        ("_run_id", "string"),
    ],
}

DUCKDB_TYPES = {
    "string": "VARCHAR",
    "date": "DATE",
    "timestamp": "TIMESTAMP",
    "boolean": "BOOLEAN",
    "integer": "BIGINT",
    "float": "DOUBLE",
}

BIGQUERY_TYPES = {
    "string": "STRING",
    "date": "DATE",
    "timestamp": "TIMESTAMP",
    "boolean": "BOOL",
    "integer": "INT64",
    "float": "FLOAT64",
}
