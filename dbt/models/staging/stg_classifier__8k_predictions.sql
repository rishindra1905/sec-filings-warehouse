-- Latest successful prediction per filing and classifier.
-- Failed attempts (status = 'error') are retried by the next run and ignored here.
with ranked as (
    select
        accession_number,
        cast(cik as {{ dbt.type_string() }}) as cik,
        classifier,
        model,
        predicted_categories,
        summary,
        input_chars,
        input_tokens,
        output_tokens,
        latency_ms,
        _loaded_at as classified_at,
        row_number() over (partition by accession_number, classifier order by _loaded_at desc) as recency_rank
    from {{ source('edgar', 'classifications_8k') }}
    where status = 'ok'
)

select * except (recency_rank)
from ranked
where recency_rank = 1
