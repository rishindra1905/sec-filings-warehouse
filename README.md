# SEC Filings Warehouse

A daily batch pipeline that loads public-company filings and financial data from
SEC EDGAR, models them into a star schema with dbt, and uses an LLM to classify
8-K event reports, with the classifier's accuracy measured on every run.

- **Python** loader with incremental watermarks, rate limiting and retries
- **DuckDB** locally (free, zero setup) or **BigQuery** in the cloud, same dbt models
- **dbt**: staging, intermediate and mart layers, incremental models, model contracts,
  38 data tests, source freshness checks, lineage docs
- **Airflow 3** DAG: extract, freshness gate, classify, `dbt build`
- **GitHub Actions** CI: lint, unit tests, full `dbt build` on sample data, DAG import test
- **LLM step** that is scored against free ground truth (precision, recall, F1 per category)

## Architecture

```mermaid
flowchart LR
    A[SEC EDGAR APIs<br/>submissions, companyfacts,<br/>8-K documents] -->|Python loader<br/>watermark + lookback| B[(raw<br/>append-only)]
    B --> C[staging<br/>dedupe, types]
    C --> D[intermediate<br/>8-K items unnested]
    D --> E[marts<br/>dims, facts, eval]
    B -->|8-Ks not yet classified| F[8-K classifier<br/>keywords or Claude]
    F --> B
    E --> G[Looker Studio dashboard]
    H[Airflow DAG daily 06:00] -.runs.-> A & F & C
```

| Layer | Models | Notes |
|---|---|---|
| raw | `companies`, `filings`, `company_facts`, `classifications_8k` | Written by Python. Append-only, every row stamped with `_loaded_at` and `_run_id`. |
| staging | `stg_edgar__*`, `stg_classifier__8k_predictions` | One row per business key (latest load wins), proper types. Views. |
| intermediate | `int_8k_declared_categories`, `int_8k_predicted_categories` | Comma-separated codes turned into rows. |
| marts | `dim_company`, `dim_date`, `fct_filings`, `fct_financial_facts`, `fct_8k_events`, `mart_quarterly_financials` | Star schema. The two big facts are incremental (merge on key). |
| marts (eval) | `llm_8k_eval_by_category`, `llm_8k_eval_summary` | Classifier quality per run. |

Run `python run.py docs` to browse the full lineage graph.

## Quick start (no account, no network, about 3 minutes)

Needs Python 3.10 to 3.13. The demo uses the sample data in `tests/fixtures`:
three **made-up** companies written in EDGAR's exact JSON and HTML formats.

**Windows (PowerShell)**

```powershell
git clone https://github.com/rishindra1905/sec-filings-warehouse.git
cd sec-filings-warehouse
py run.py setup
py run.py demo
```

**macOS / Linux**

```bash
git clone https://github.com/rishindra1905/sec-filings-warehouse.git
cd sec-filings-warehouse
python3 run.py setup
python3 run.py demo
```

`demo` loads the sample data into `demo.duckdb`, classifies the 8-Ks, runs
`dbt build` (55 models and tests) and prints a summary like:

```
marts.fct_filings                    17 rows
marts.fct_8k_events                  13 rows
classifier  filings_scored  exact_match  precision  recall  f1
keywords    10              0.80         0.87       1.00    0.93
```

Other tasks: `run.py test` (lint and unit tests), `run.py docs` (dbt docs in your browser).

## Run it on real SEC data

SEC requires every automated client to send a User-Agent with an app name and a
contact email, and to stay under 10 requests per second (the loader uses 5).

```powershell
# Windows
$env:SEC_USER_AGENT = "sec-filings-warehouse your-email@example.com"
py run.py live
```

```bash
# macOS / Linux
export SEC_USER_AGENT="sec-filings-warehouse your-email@example.com"
python3 run.py live
```

This loads 2026 filings and financial facts for the companies in
`config/watchlist.csv` into `warehouse.duckdb`. Edit that file to track other
companies (find a CIK at sec.gov/edgar/searchedgar/companysearch). Each later
run only fetches what is new.

## Run it on BigQuery

1. Install the cloud extras: `.venv/Scripts/pip install -r requirements-cloud.txt`
   (Windows) or `.venv/bin/pip install -r requirements-cloud.txt`.
2. Sign in once: `gcloud auth application-default login`.
3. Set `WAREHOUSE=bigquery`, `DBT_TARGET=prod` and `GCP_PROJECT=<your project>` (see `.env.example`).

The loader uses load jobs rather than streaming inserts, so it works in the
BigQuery free sandbox. Raw tables are partitioned by load date, and the dbt
profile refuses any query that would bill more than 1 GB. Sandbox tables expire
after 60 days unless billing is enabled. The sandbox also blocks DML, so a second
`dbt build` cannot merge into the incremental facts there; use
`dbt build --full-refresh` instead.

## Run it on Airflow

Airflow does not run natively on Windows, so use Docker (Docker Desktop on
Windows or Mac):

```bash
cp .env.example .env        # then set SEC_USER_AGENT
docker compose up --build
```

Open http://localhost:8080 (the password is printed in the container log) and
trigger `sec_filings_daily`. The DAG runs daily at 06:00 New York time:

`extract_load` → `check_source_freshness` → `classify_8ks` → `dbt_build`

Each task calls the same command you can run by hand (`python -m sec_pipeline extract-load`,
`dbt build`), so a failure can be reproduced outside Airflow.

## The LLM step: classifying 8-Ks, and how it is measured

An 8-K is filed when something material happens: earnings, an executive leaving,
an acquisition, a new credit facility. Every 8-K declares item codes
(`2.02` = earnings, `5.02` = officer or director change), and EDGAR exposes them
as data. That gives a label for every 8-K for free, so the classifier can be
scored on every run instead of on a small hand-labeled set.

1. `classify` fetches each new 8-K, converts the HTML to text and **removes every
   "Item X.XX" heading**, so the classifier cannot simply read the answer
   (that would be label leakage).
2. A classifier predicts one or more of 16 event categories
   (`dbt/seeds/form_8k_item_categories.csv` maps item codes to categories).
3. dbt compares predictions with the declared items:
   `llm_8k_eval_by_category` gives precision, recall and F1 per category,
   `llm_8k_eval_summary` gives exact-match rate, micro F1, latency and tokens.

Two classifiers share one interface, so they are compared on the same filings:

| Classifier | Cost | How |
|---|---|---|
| `keywords` (default) | free | One regex per category. The baseline any paid model must beat. |
| `claude` | paid per token | Claude through the Anthropic SDK, with a JSON schema so every reply parses. Also writes a one-sentence summary used in `fct_8k_events`. |

Set `CLASSIFIER=claude` and `ANTHROPIC_API_KEY` to use Claude. The default model
is `claude-opus-5-5`; set `CLAUDE_MODEL` to compare others. `CLASSIFY_BATCH_LIMIT`
(default 50) caps how many filings one run sends.

On the sample data the keyword baseline already gets 0.93 F1, but its mistakes
are instructive: "amended and **restated** Bylaws" triggers `restatement`, and
"shareholders **elected** directors" triggers `executive_change`. That is the
kind of context a language model should get right.

## Design choices

- **Append-only raw layer, dedupe in staging.** The loader never updates rows,
  so a re-run or a crash halfway through cannot corrupt anything. Staging keeps
  the latest copy of each key with `row_number()`.
- **Watermark plus lookback.** Each company's newest loaded filing date is the
  watermark; every run re-reads 3 extra days to catch late filings. Duplicates
  from the overlap are expected and harmless.
- **Incremental facts merged on a key.** `fct_filings` and `fct_financial_facts`
  only process rows loaded since the last run and merge on `accession_number`
  or `fact_id`, so a re-loaded record updates its row.
- **Restatements.** The same period is often reported more than once.
  `mart_quarterly_financials` keeps the most recently filed value.
- **One codebase, two warehouses.** dbt's cross-database macros (`dbt.hash`,
  `dbt.concat`, `dbt.date_spine`, `dbt.listagg`) plus one small dispatched macro
  (`split_to_rows`) let the same models run on DuckDB and BigQuery.
- **Contracts on the core tables.** `dim_company` and `fct_filings` enforce column
  names and types, so a change that would break the dashboard fails the build.
- **No dbt packages.** The two generic tests normally taken from `dbt_utils` are
  written in `dbt/tests/generic`, so the project builds offline.
- **A bad company does not stop the run.** A missing CIK is logged and counted
  (`failed_ciks`), and the rest of the watchlist still loads.

## Repository layout

```
sec_pipeline/        Python: EDGAR client, extract, load, classify, CLI
dbt/                 dbt project (models, seeds, tests, macros, profiles.yml)
dags/                Airflow DAG
config/watchlist.csv companies to track
tests/               pytest tests and the sample data (tests/fixtures)
run.py               setup / demo / test / docs / live, on any OS
docker-compose.yml   Airflow in Docker
.github/workflows/   CI
```

## Tested on

Runs done in December 2026:

- **Windows 11, Python 3.11.3:** `py run.py setup`, `py run.py demo` (54 of 54 dbt nodes pass) and
  `py run.py test` (14 tests; the DAG test is skipped without Airflow installed) pass.
- **Live SEC EDGAR from Windows:** `py run.py live` loaded the 10 watchlist companies: 26,441 filings
  dated 2026-01-02 to 2026-12-04, 996 financial facts and 195 quarterly rows. All 54 dbt nodes pass on
  the real data.
- **8-K classifier on real filings:** every 2026 8-K from the watchlist (133 filings), with the item
  headings removed and scored against the items each filer declared. The keyword baseline labeled 50 of
  them (one `CLASSIFY_BATCH_LIMIT` batch); Claude (`claude-haiku-5-5`) labeled all 133, with no errors.
  On the 50 filings both labeled:

  | Classifier | Exact match | Precision | Recall | F1 |
  |---|---|---|---|---|
  | keywords | 0.12 | 0.33 | 0.54 | 0.41 |
  | claude-haiku-5-5 | 0.26 | 0.55 | 0.88 | 0.68 |

  On all 133 filings Haiku scored F1 0.73 (precision 0.62, recall 0.90), at about 1.5 seconds and
  3,300 input tokens per filing. The keyword baseline drops from 0.93 F1 on the sample data to 0.41 on
  real 8-Ks.
- **BigQuery free sandbox (no billing account), from Windows:** the sample data loaded with load jobs
  into `sec_raw`, and `dbt build` passed all 54 nodes on BigQuery with the same row counts and
  classifier scores as DuckDB (exact match 0.80, F1 0.93). The first run caught one test that compared
  a date with a timestamp, which DuckDB allows and BigQuery does not; it is fixed. A second plain
  `dbt build` fails in the sandbox ("DML queries are not allowed in the free tier"), and
  `dbt build --full-refresh` passes.
- **CI (Ubuntu, Python 3.12):** lint, format, unit tests, the full dbt build on the sample data, and
  the Airflow DAG import test on every push.
- **Not run yet:** live SEC data on BigQuery, the Airflow DAG in Docker, and the default
  `claude-opus-5-5` model.

## Not done yet

- Looker Studio dashboard on the BigQuery marts (the dbt exposure is in place).
- dbt docs published to GitHub Pages.
