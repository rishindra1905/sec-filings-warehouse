-- What each classifier predicted, one row per filing, classifier and category.
select distinct
    p.accession_number,
    p.classifier,
    trim(category) as category
from {{ ref('stg_classifier__8k_predictions') }} as p
{{ split_to_rows('p.predicted_categories', 'category') }}
where p.predicted_categories is not null and p.predicted_categories != ''
