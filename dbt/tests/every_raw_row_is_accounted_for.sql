-- Fails if a raw row disappears without being counted as a duplicate or a rejection.
select *
from {{ ref('mart_load_quality') }}
where raw_rows <> used_rows + duplicate_rows + rejected_rows
    or (status = 'succeeded' and raw_rows <> rows_inserted)
