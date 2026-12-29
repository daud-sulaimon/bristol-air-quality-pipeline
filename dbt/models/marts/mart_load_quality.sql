-- What happened to every row in each load: used, replaced by a later copy, or rejected.
with readings as (
    select
        batch_id,
        count(*) as raw_rows,
        count(*) filter (where reject_reason is not null) as rejected_rows
    from {{ ref('stg_readings') }}
    group by batch_id
),

ranked as (
    select
        batch_id,
        count(*) filter (where version_rank = 1) as used_rows,
        count(*) filter (where version_rank > 1) as duplicate_rows
    from {{ ref('int_readings_ranked') }}
    group by batch_id
)

select
    batches.batch_id,
    batches.source,
    batches.source_name,
    batches.status,
    batches.finished_at,
    batches.rows_read,
    batches.rows_inserted,
    coalesce(readings.raw_rows, 0) as raw_rows,
    coalesce(ranked.used_rows, 0) as used_rows,
    coalesce(ranked.duplicate_rows, 0) as duplicate_rows,
    coalesce(readings.rejected_rows, 0) as rejected_rows
from {{ source('raw', 'load_batches') }} as batches
left join readings using (batch_id)
left join ranked using (batch_id)
