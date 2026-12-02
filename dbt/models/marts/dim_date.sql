-- A calendar table so dashboards can group by quarter, month or weekday
-- without date math in every query.
with days as (
    {{ dbt.date_spine(
        datepart="day",
        start_date="cast('2000-01-01' as date)",
        end_date="cast('2031-01-01' as date)"
    ) }}
)

select
    cast(date_day as date) as date_day,
    extract(year from date_day) as calendar_year,
    extract(quarter from date_day) as calendar_quarter,
    extract(month from date_day) as calendar_month,
    {{ dbt.concat([
        "cast(extract(year from date_day) as " ~ dbt.type_string() ~ ")",
        "'-Q'",
        "cast(extract(quarter from date_day) as " ~ dbt.type_string() ~ ")"
    ]) }} as year_quarter,
    {{ dbt.date_trunc('month', 'date_day') }} as month_start
from days
