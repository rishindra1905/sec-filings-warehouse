-- One row per reported XBRL fact, labeled with a friendly metric name.
-- Incremental on load time; merge key is the fact_id built in staging.
{{ config(
    materialized='incremental',
    unique_key='fact_id',
    on_schema_change='append_new_columns'
) }}

select
    f.fact_id,
    f.cik,
    c.metric_name,
    c.statement,
    f.taxonomy,
    f.concept,
    f.unit,
    f.period_start,
    f.period_end,
    -- Income and cash-flow facts cover a period; balance sheet facts are a point in time.
    case when f.period_start is null then 'instant' else 'duration' end as period_type,
    {{ dbt.datediff('f.period_start', 'f.period_end', 'day') }} + 1 as period_days,
    f.value,
    f.fiscal_year,
    f.fiscal_period,
    f.form,
    f.accession_number,
    f.filed_date,
    f._loaded_at
from {{ ref('stg_edgar__company_facts') }} as f
inner join {{ ref('xbrl_concepts') }} as c
    on c.taxonomy = f.taxonomy and c.concept = f.concept

{% if is_incremental() %}
where f._loaded_at > (select max(_loaded_at) from {{ this }})
{% endif %}
