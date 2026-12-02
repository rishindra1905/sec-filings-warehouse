-- How well each classifier recovers the declared 8-K categories, per category.
-- Only filings the classifier actually labeled are scored.
--   true positive  = predicted and declared
--   false positive = predicted, not declared
--   false negative = declared, not predicted
with scored_filings as (
    select distinct accession_number, classifier
    from {{ ref('stg_classifier__8k_predictions') }}
),

truth as (
    select s.classifier, d.accession_number, d.category
    from {{ ref('int_8k_declared_categories') }} as d
    inner join scored_filings as s on s.accession_number = d.accession_number
),

predicted as (
    select classifier, accession_number, category
    from {{ ref('int_8k_predicted_categories') }}
),

outcomes as (
    select
        coalesce(t.classifier, p.classifier) as classifier,
        coalesce(t.category, p.category) as category,
        case when t.category is not null and p.category is not null then 1 else 0 end as tp,
        case when t.category is null then 1 else 0 end as fp,
        case when p.category is null then 1 else 0 end as fn
    from truth as t
    full outer join predicted as p
        on p.classifier = t.classifier
       and p.accession_number = t.accession_number
       and p.category = t.category
),

totals as (
    select
        classifier,
        category,
        sum(tp) as true_positives,
        sum(fp) as false_positives,
        sum(fn) as false_negatives,
        sum(tp) + sum(fn) as support
    from outcomes
    group by 1, 2
)

select
    *,
    {{ safe_divide('true_positives', 'true_positives + false_positives') }} as precision,
    {{ safe_divide('true_positives', 'true_positives + false_negatives') }} as recall,
    {{ safe_divide('2 * true_positives', '2 * true_positives + false_positives + false_negatives') }} as f1
from totals
