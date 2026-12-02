{#
  Fails when the same combination of columns appears more than once.
  (dbt_utils has a version of this; writing it here keeps the project
  free of package downloads and shows how a generic test works.)
#}
{% test unique_combination_of_columns(model, columns) %}
select {{ columns | join(', ') }}, count(*) as occurrences
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
