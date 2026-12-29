-- Average day at each station, by year. Hours are UK local time because traffic follows the clock.
select
    stations.station_name,
    measurements.station_id,
    measurements.pollutant_code,
    extract(year from measurements.measured_at_local)::int as year,
    extract(isodow from measurements.measured_at_local) >= 6 as is_weekend,
    extract(hour from measurements.measured_at_local)::int as local_hour,
    avg(measurements.value) as mean_value,
    count(*) as readings
from {{ ref('fct_measurements') }} as measurements
inner join {{ ref('stations') }} as stations using (station_id)
group by 1, 2, 3, 4, 5, 6
