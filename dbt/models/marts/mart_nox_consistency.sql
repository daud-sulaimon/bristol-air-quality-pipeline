-- NOx is reported as NO2 plus NO times 1.533, so NO2 can also be worked out from the other two.
-- A steady gap between the recorded and implied NO2 means one of the three was converted wrongly.
select
    stations.station_name,
    readings.station_id,
    extract(year from readings.measured_at at time zone 'UTC')::int as year,
    count(*) as hours,
    avg(readings.no2) as recorded_no2,
    avg(readings.nox - 1.533 * readings.no) as implied_no2,
    avg((abs(readings.nox - (readings.no2 + 1.533 * readings.no)) > 5)::int) as mismatched_share
from {{ ref('int_readings_ranked') }} as readings
inner join {{ ref('stations') }} as stations using (station_id)
where readings.version_rank = 1
    and num_nulls(readings.nox, readings.no2, readings.no) = 0
group by stations.station_name, readings.station_id, year
