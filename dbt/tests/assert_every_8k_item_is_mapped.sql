-- Warn when EDGAR uses an 8-K item code that our seed does not map yet,
-- so the item map gets updated instead of silently losing events.
{{ config(severity='warn') }}
select accession_number, category
from {{ ref('int_8k_declared_categories') }}
where category = 'unmapped_item'
