"""Write raw rows to the warehouse and read back what the loader needs.

Two implementations share one small interface:
  - DuckDBWarehouse: a single local file, free, used for development and CI
  - BigQueryWarehouse: the cloud target (GCP free tier / sandbox)

The loader only ever appends. It never updates or deletes raw rows.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Protocol

from .config import Settings
from .schemas import BIGQUERY_TYPES, DUCKDB_TYPES, RAW_TABLES

log = logging.getLogger(__name__)


class Warehouse(Protocol):
    def ensure_raw_tables(self) -> None: ...
    def append(self, table: str, rows: list[dict]) -> int: ...
    def query(self, sql: str) -> list[tuple]: ...
    def table_ref(self, table: str) -> str: ...


def watermarks(wh: Warehouse, table: str, date_column: str) -> dict[str, date]:
    """Latest date already loaded per company, e.g. max(filing_date) by cik."""
    rows = wh.query(f"select cik, max({date_column}) from {wh.table_ref(table)} group by cik")
    return {cik: d for cik, d in rows if d is not None}


def pending_8k_filings(wh: Warehouse, classifier: str, limit: int) -> list[tuple[str, str, str]]:
    """8-Ks that are loaded but not yet classified by this classifier.

    Returns (cik, accession_number, primary_document), newest first.
    """
    filings, done = wh.table_ref("filings"), wh.table_ref("classifications_8k")
    sql = f"""
        select distinct f.cik, f.accession_number, f.primary_document, f.filing_date
        from {filings} f
        left join {done} c
          on c.accession_number = f.accession_number
         and c.classifier = '{classifier}'
         and c.status = 'ok'
        where f.form = '8-K' and c.accession_number is null
        order by f.filing_date desc
        limit {int(limit)}
    """
    return [(cik, acc, doc) for cik, acc, doc, _ in wh.query(sql)]


class DuckDBWarehouse:
    def __init__(self, path: Path, schema: str = "raw"):
        import duckdb

        self.con = duckdb.connect(str(path))
        self.schema = schema

    def table_ref(self, table: str) -> str:
        return f"{self.schema}.{table}"

    def ensure_raw_tables(self) -> None:
        self.con.execute(f"create schema if not exists {self.schema}")
        for table, columns in RAW_TABLES.items():
            cols = ", ".join(f"{name} {DUCKDB_TYPES[kind]}" for name, kind in columns)
            self.con.execute(f"create table if not exists {self.table_ref(table)} ({cols})")

    def append(self, table: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        names = [name for name, _ in RAW_TABLES[table]]
        placeholders = ", ".join("?" for _ in names)
        self.con.executemany(
            f"insert into {self.table_ref(table)} ({', '.join(names)}) values ({placeholders})",
            [[row.get(n) for n in names] for row in rows],
        )
        return len(rows)

    def query(self, sql: str) -> list[tuple]:
        return self.con.execute(sql).fetchall()

    def close(self) -> None:
        self.con.close()


class BigQueryWarehouse:
    def __init__(self, project: str, dataset: str, location: str = "US"):
        from google.cloud import bigquery  # imported lazily: only needed for the cloud target

        self.bq = bigquery
        self.client = bigquery.Client(project=project, location=location)
        self.project, self.dataset, self.location = project, dataset, location

    def table_ref(self, table: str) -> str:
        return f"`{self.project}.{self.dataset}.{table}`"

    def _schema(self, table: str):
        return [self.bq.SchemaField(name, BIGQUERY_TYPES[kind]) for name, kind in RAW_TABLES[table]]

    def ensure_raw_tables(self) -> None:
        dataset = self.bq.Dataset(f"{self.project}.{self.dataset}")
        dataset.location = self.location
        self.client.create_dataset(dataset, exists_ok=True)
        for table in RAW_TABLES:
            ref = self.bq.Table(f"{self.project}.{self.dataset}.{table}", schema=self._schema(table))
            if table != "companies":
                # Partition by load day so daily queries scan only new data.
                ref.time_partitioning = self.bq.TimePartitioning(field="_loaded_at")
            self.client.create_table(ref, exists_ok=True)

    def append(self, table: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        # A load job (not streaming inserts) works in the free sandbox and is free of charge.
        job = self.client.load_table_from_json(
            [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in r.items()} for r in rows],
            f"{self.project}.{self.dataset}.{table}",
            job_config=self.bq.LoadJobConfig(
                schema=self._schema(table),
                write_disposition=self.bq.WriteDisposition.WRITE_APPEND,
            ),
        )
        job.result()
        return len(rows)

    def query(self, sql: str) -> list[tuple]:
        return [tuple(r.values()) for r in self.client.query(sql).result()]


def get_warehouse(settings: Settings) -> Warehouse:
    if settings.warehouse == "duckdb":
        return DuckDBWarehouse(settings.duckdb_path)
    if settings.warehouse == "bigquery":
        if not settings.gcp_project:
            raise ValueError("Set GCP_PROJECT to use the BigQuery warehouse")
        return BigQueryWarehouse(settings.gcp_project, settings.bq_raw_dataset, settings.bq_location)
    raise ValueError(f"Unknown WAREHOUSE={settings.warehouse!r} (expected duckdb or bigquery)")
