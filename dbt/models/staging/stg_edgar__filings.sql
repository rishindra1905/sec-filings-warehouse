-- One row per filing. The loader re-reads a few days on every run, so the
-- same filing can arrive more than once; keep the latest copy.
with ranked as (
    select
        accession_number,
        cast(cik as {{ dbt.type_string() }}) as cik,
        form,
        cast(filing_date as date) as filing_date,
        cast(report_date as date) as report_date,
        acceptance_datetime,
        nullif(items, '') as items,
        primary_document,
        is_xbrl,
        size_bytes,
        _loaded_at,
        row_number() over (partition by accession_number order by _loaded_at desc) as recency_rank
    from {{ source('edgar', 'filings') }}
)

select
    * except (recency_rank, acceptance_datetime),
    -- EDGAR gives "2026-08-05T16:05:12.000Z"; keep it as a timestamp.
    cast(replace(replace(acceptance_datetime, 'T', ' '), 'Z', '') as timestamp) as accepted_at,
    -- Link to the filing's folder on sec.gov, handy in a dashboard.
    {{ dbt.concat([
        "'https://www.sec.gov/Archives/edgar/data/'",
        "cik",
        "'/'",
        "replace(accession_number, '-', '')",
        "'/'",
        "primary_document"
    ]) }} as document_url
from ranked
where recency_rank = 1
