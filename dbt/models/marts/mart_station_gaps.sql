-- Periods longer than the threshold when a station recorded nothing at all.
with hours as (
    select distinct station_id, measured_at
    from {{ ref('fct_measurements') }}
),

steps as (
    select
        station_id,
        measured_at as last_reading_at,
        lead(measured_at) over (partition by station_id order by measured_at) as next_reading_at,
        max(measured_at) over () as newest_reading_at
    from hours
)

select
    stations.station_name,
    steps.station_id,
    steps.last_reading_at,
    steps.next_reading_at,
    steps.next_reading_at is null as is_ongoing,
    extract(
        epoch from coalesce(steps.next_reading_at, steps.newest_reading_at) - steps.last_reading_at
    )::int / 3600 as hours_without_data
from steps
inner join {{ ref('stations') }} as stations using (station_id)
where coalesce(steps.next_reading_at, steps.newest_reading_at) - steps.last_reading_at
    > interval '{{ var("gap_threshold_hours") }} hours'
