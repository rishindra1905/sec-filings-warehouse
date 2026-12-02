-- A duration fact must end after it starts and cover at most about a year and a half.
select fact_id, period_start, period_end, period_days
from {{ ref('fct_financial_facts') }}
where period_type = 'duration'
  and (period_end < period_start or period_days > 550)
