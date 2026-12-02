select
    cik,
    company_name,
    primary_ticker,
    primary_exchange,
    sic_code,
    sic_description,
    entity_type,
    state_of_incorporation,
    fiscal_year_end
from {{ ref('stg_edgar__companies') }}
