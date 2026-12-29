-- Choose one version of each station-hour. The council's history file has been checked and corrected,
-- so it beats a live reading. After that the newest load wins, then the row with more values.
select
    *,
    row_number() over (
        partition by station_id, measured_at
        order by
            (source = 'council_history') desc,
            batch_id desc,
            num_nonnulls({{ measurement_columns() | join(', ') }}) desc,
            row_hash
    ) as version_rank
from {{ ref('stg_readings') }}
where reject_reason is null
