with activity as (
    select
        station_id,
        min(measured_at) as first_measured_at,
        max(measured_at) as last_measured_at
    from {{ ref('fct_measurements') }}
    group by station_id
)

select
    stations.*,
    activity.first_measured_at,
    activity.last_measured_at,
    -- Compared with the newest reading anywhere, so old datasets do not make every station stale.
    coalesce(
        activity.last_measured_at
        >= max(activity.last_measured_at) over ()
        - interval '{{ var("gap_threshold_hours") }} hours',
        false
    ) as is_reporting
from {{ ref('stations') }} as stations
left join activity using (station_id)
