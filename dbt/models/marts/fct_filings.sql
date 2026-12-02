-- One row per filing. Incremental: each run only processes rows loaded
-- since the last run, then merges on accession_number (so a re-loaded
-- filing updates its row instead of creating a duplicate).
{{ config(
    materialized='incremental',
    unique_key='accession_number',
    on_schema_change='append_new_columns'
) }}

select
    f.accession_number,
    f.cik,
    f.form,
    f.filing_date,
    f.report_date,
    f.accepted_at,
    f.items,
    case
        when f.items is null then 0
        else length(f.items) - length(replace(f.items, ',', '')) + 1
    end as item_count,
    f.is_xbrl,
    f.size_bytes,
    f.document_url,
    f._loaded_at
from {{ ref('stg_edgar__filings') }} as f

{% if is_incremental() %}
where f._loaded_at > (select max(_loaded_at) from {{ this }})
{% endif %}
