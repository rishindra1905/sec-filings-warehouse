-- One row per company: the most recently loaded profile wins.
with ranked as (
    select
        cast(cik as {{ dbt.type_string() }}) as cik,
        name as company_name,
        nullif({{ dbt.split_part('tickers', "','", 1) }}, '') as primary_ticker,
        tickers,
        nullif({{ dbt.split_part('exchanges', "','", 1) }}, '') as primary_exchange,
        sic as sic_code,
        sic_description,
        entity_type,
        state_of_incorporation,
        fiscal_year_end,
        _loaded_at,
        row_number() over (partition by cik order by _loaded_at desc) as recency_rank
    from {{ source('edgar', 'companies') }}
)

select * except (recency_rank)
from ranked
where recency_rank = 1
