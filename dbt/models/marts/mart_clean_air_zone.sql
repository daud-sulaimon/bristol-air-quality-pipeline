-- 364 days is exactly 52 weeks, so a Monday morning is compared with a Monday morning.
-- Weather still differs from year to year, so a change here is not proof of what caused it.
{% set zone_start = "'2022-11-28 00:00+00'::timestamptz" %}

with no2 as (
    select station_id, measured_at, value
    from {{ ref('fct_measurements') }}
    where pollutant_code = 'no2'
),

pairs as (
    select
        after_zone.station_id,
        before_zone.value as value_before,
        after_zone.value as value_after
    from no2 as after_zone
    inner join no2 as before_zone
        on after_zone.station_id = before_zone.station_id
        and before_zone.measured_at = after_zone.measured_at - interval '8736 hours'
    where after_zone.measured_at >= {{ zone_start }}
        and after_zone.measured_at < {{ zone_start }} + interval '8736 hours'
)

select
    stations.station_id,
    stations.station_name,
    avg(pairs.value_before) as mean_before,
    avg(pairs.value_after) as mean_after,
    100 * (avg(pairs.value_after) / avg(pairs.value_before) - 1) as percent_change,
    count(*) as paired_hours
from pairs
inner join {{ ref('stations') }} as stations using (station_id)
group by stations.station_id, stations.station_name
