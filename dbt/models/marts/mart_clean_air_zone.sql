-- 364 days is exactly 52 weeks, so a Monday morning is compared with a Monday morning.
-- Weather still differs from year to year, so a change here is not proof of what caused it.
{% set zone_start = "'2022-11-28 00:00+00'::timestamptz" %}
{% set hours_in_year = 364 * 24 %}

with no2 as (
    select station_id, measured_at, value
    from {{ ref('fct_measurements') }}
    where pollutant_code = 'no2'
),

pairs as (
    select
        before_zone.station_id,
        years.year_of_zone,
        before_zone.value as value_before,
        after_zone.value as value_after
    from no2 as before_zone
    cross join generate_series(1, 3) as years (year_of_zone)
    inner join no2 as after_zone
        on after_zone.station_id = before_zone.station_id
        and after_zone.measured_at
            = before_zone.measured_at + years.year_of_zone * interval '{{ hours_in_year }} hours'
    where before_zone.measured_at >= {{ zone_start }} - interval '{{ hours_in_year }} hours'
        and before_zone.measured_at < {{ zone_start }}
)

select
    stations.station_id,
    stations.station_name,
    pairs.year_of_zone,
    avg(pairs.value_before) as mean_before,
    avg(pairs.value_after) as mean_after,
    100 * (avg(pairs.value_after) / avg(pairs.value_before) - 1) as percent_change,
    count(*) as paired_hours
from pairs
inner join {{ ref('stations') }} as stations using (station_id)
group by stations.station_id, stations.station_name, pairs.year_of_zone
having count(*) >= {{ var('min_annual_capture') }} * {{ hours_in_year }}
