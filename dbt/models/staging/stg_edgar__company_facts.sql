-- One row per reported fact. A fact is identified by what was measured
-- (concept + unit), for which period, in which filing.
with ranked as (
    select
        cast(cik as {{ dbt.type_string() }}) as cik,
        taxonomy,
        concept,
        unit,
        cast(period_start as date) as period_start,
        cast(period_end as date) as period_end,
        value,
        accession_number,
        fiscal_year,
        fiscal_period,
        form,
        cast(filed_date as date) as filed_date,
        frame,
        _loaded_at,
        row_number() over (
            partition by cik, taxonomy, concept, unit, period_start, period_end, accession_number
            order by _loaded_at desc
        ) as recency_rank
    from {{ source('edgar', 'company_facts') }}
)

select
    {{ dbt.hash(dbt.concat([
        "cik", "'|'", "taxonomy", "'|'", "concept", "'|'", "unit", "'|'",
        "coalesce(cast(period_start as " ~ dbt.type_string() ~ "), '')", "'|'",
        "cast(period_end as " ~ dbt.type_string() ~ ")", "'|'",
        "accession_number"
    ])) }} as fact_id,
    * except (recency_rank)
from ranked
where recency_rank = 1
