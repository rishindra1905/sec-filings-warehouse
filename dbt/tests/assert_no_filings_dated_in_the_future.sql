-- A filing date after today means a parsing bug (or a time zone mistake).
select accession_number, filing_date
from {{ ref('fct_filings') }}
where filing_date > cast({{ dbt.current_timestamp() }} as date)
