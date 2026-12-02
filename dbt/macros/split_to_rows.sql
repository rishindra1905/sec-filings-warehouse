{#
  Turn a comma-separated column into one row per value.
  "2.02,9.01" -> two rows, "2.02" and "9.01".

  Used in a FROM clause:  from {{ ref('x') }} as t {{ split_to_rows('t.items', 'item') }}
  DuckDB and BigQuery spell this differently, so dbt picks the right version
  for the active adapter (adapter.dispatch).
#}
{% macro split_to_rows(column, alias) -%}
    {{ return(adapter.dispatch('split_to_rows')(column, alias)) }}
{%- endmacro %}

{% macro default__split_to_rows(column, alias) -%}
    cross join unnest(string_split({{ column }}, ',')) as _split({{ alias }})
{%- endmacro %}

{% macro bigquery__split_to_rows(column, alias) -%}
    cross join unnest(split({{ column }}, ',')) as {{ alias }}
{%- endmacro %}
