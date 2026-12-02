-- Wide table for the dashboard: one row per company and reporting period,
-- with the headline metrics side by side.
--
-- The same period is often reported more than once (a 10-Q, then again
-- as the prior-year column of next year's filing, sometimes restated).
-- We keep the most recently filed value, which reflects any restatement.
with latest as (
    select
        cik,
        metric_name,
        period_end,
        period_type,
        period_days,
        fiscal_year,
        fiscal_period,
        value,
        row_number() over (
            partition by cik, metric_name, period_end, period_days
            order by filed_date desc, accession_number desc
        ) as recency_rank
    from {{ ref('fct_financial_facts') }}
    where unit in ('USD', 'USD/shares')
),

durations as (
    -- Keep quarterly (about 90 days) and annual (about 365 days) periods; skip year-to-date figures.
    select * from latest
    where recency_rank = 1
      and (period_type = 'instant' or period_days between 80 and 100 or period_days between 350 and 380)
)

select
    cik,
    period_end,
    case
        when period_type = 'instant' then 'point_in_time'
        when period_days between 80 and 100 then 'quarter'
        else 'year'
    end as period_length,
    max(fiscal_year) as fiscal_year,
    max(fiscal_period) as fiscal_period,
    max(case when metric_name = 'revenue' then value end) as revenue,
    max(case when metric_name = 'net_income' then value end) as net_income,
    max(case when metric_name = 'operating_income' then value end) as operating_income,
    max(case when metric_name = 'eps_diluted' then value end) as eps_diluted,
    max(case when metric_name = 'total_assets' then value end) as total_assets,
    max(case when metric_name = 'stockholders_equity' then value end) as stockholders_equity,
    max(case when metric_name = 'cash' then value end) as cash
from durations
group by 1, 2, 3
