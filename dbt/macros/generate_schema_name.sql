{#
  By default dbt names schemas "<target schema>_<custom schema>" (main_staging).
  We want plain names (staging, intermediate, marts, reference) in every target,
  so the same SQL and dashboards work against DuckDB and BigQuery.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name else target.schema }}
{%- endmacro %}
