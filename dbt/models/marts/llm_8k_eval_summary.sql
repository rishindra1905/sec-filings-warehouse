-- One row per classifier: overall quality, speed and token use.
with per_category as (
    select
        classifier,
        sum(true_positives) as tp,
        sum(false_positives) as fp,
        sum(false_negatives) as fn
    from {{ ref('llm_8k_eval_by_category') }}
    group by 1
),

truth_sets as (
    select accession_number, {{ dbt.listagg('category', "','", 'order by category') }} as categories
    from {{ ref('int_8k_declared_categories') }}
    group by 1
),

prediction_sets as (
    select classifier, accession_number, {{ dbt.listagg('category', "','", 'order by category') }} as categories
    from {{ ref('int_8k_predicted_categories') }}
    group by 1, 2
),

exact as (
    select
        p.classifier,
        count(*) as filings_scored,
        sum(case when p.categories = coalesce(t.categories, 'other_event') then 1 else 0 end) as exact_matches
    from prediction_sets as p
    left join truth_sets as t on t.accession_number = p.accession_number
    group by 1
),

cost as (
    select
        classifier,
        max(model) as model,
        avg(latency_ms) as avg_latency_ms,
        sum(input_tokens) as total_input_tokens,
        sum(output_tokens) as total_output_tokens
    from {{ ref('stg_classifier__8k_predictions') }}
    group by 1
)

select
    e.classifier,
    c.model,
    e.filings_scored,
    {{ safe_divide('e.exact_matches', 'e.filings_scored') }} as exact_match_rate,
    {{ safe_divide('pc.tp', 'pc.tp + pc.fp') }} as micro_precision,
    {{ safe_divide('pc.tp', 'pc.tp + pc.fn') }} as micro_recall,
    {{ safe_divide('2 * pc.tp', '2 * pc.tp + pc.fp + pc.fn') }} as micro_f1,
    c.avg_latency_ms,
    c.total_input_tokens,
    c.total_output_tokens
from exact as e
inner join per_category as pc on pc.classifier = e.classifier
inner join cost as c on c.classifier = e.classifier
