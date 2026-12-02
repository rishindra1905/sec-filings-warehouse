-- What each 8-K says it is about, from the item codes the filer declared.
-- "2.02,9.01" -> one row per item -> mapped to an event category.
-- This is the ground truth the classifier is scored against.
with items as (
    select
        f.accession_number,
        f.cik,
        f.filing_date,
        trim(item) as item
    from {{ ref('stg_edgar__filings') }} as f
    {{ split_to_rows('f.items', 'item') }}
    where f.form = '8-K' and f.items is not null
)

select distinct
    items.accession_number,
    items.cik,
    items.filing_date,
    coalesce(map.category, 'unmapped_item') as category
from items
left join {{ ref('form_8k_item_categories') }} as map
    on map.item = items.item
where coalesce(map.category, '') != 'exhibits'  -- 9.01 lists attachments, it is not an event
