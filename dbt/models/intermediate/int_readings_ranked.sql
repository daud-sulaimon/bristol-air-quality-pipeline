-- The source repeats some station-hours. The later copy is the more complete one, so it wins.
select
    *,
    row_number() over (
        partition by station_id, measured_at
        order by batch_id desc, source_object_id desc nulls last, row_hash
    ) as version_rank
from {{ ref('stg_readings') }}
where reject_reason is null
