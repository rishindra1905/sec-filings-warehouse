-- One row per 8-K per declared event category (what the filer said happened),
-- with the best available one-sentence summary from the classifier.
with summaries as (
    select
        accession_number,
        summary,
        row_number() over (
            partition by accession_number
            order by case when classifier = 'claude' then 0 else 1 end, classified_at desc
        ) as pick
    from {{ ref('stg_classifier__8k_predictions') }}
    where summary is not null and summary != ''
)

select
    d.accession_number,
    d.category,
    d.cik,
    d.filing_date,
    s.summary
from {{ ref('int_8k_declared_categories') }} as d
left join summaries as s
    on s.accession_number = d.accession_number and s.pick = 1
