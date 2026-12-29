{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key=['station_id', 'measured_at'],
        indexes=[
            {'columns': ['station_id', 'measured_at', 'pollutant_code'], 'unique': true},
            {'columns': ['batch_id']},
        ],
        post_hook='analyze {{ this }}',
    )
}}

-- One row per station, hour and pollutant.
-- The unique key is the station-hour, so a corrected reading replaces all of its old values.
with readings as (
    select *
    from {{ ref('int_readings_ranked') }}
    where version_rank = 1
    {% if is_incremental() %}
        and batch_id > (select coalesce(max(batch_id), 0) from {{ this }})
    {% endif %}
)

select
    readings.station_id,
    readings.measured_at,
    readings.measured_at at time zone 'Europe/London' as measured_at_local,
    measurement.pollutant_code,
    measurement.value,
    case
        -- NOx is reported as NO2 plus NO converted to its NO2 equivalent (46/30 by mass).
        when measurement.pollutant_code in ('nox', 'no2', 'no')
            and abs(readings.nox - (readings.no2 + readings.no * 1.533)) > 5
            then 'nox_mismatch'
        -- PM2.5 is part of PM10, so it cannot be larger.
        when measurement.pollutant_code in ('pm10', 'pm2_5') and readings.pm2_5 > readings.pm10
            then 'pm_mismatch'
        when measurement.pollutant_code <> 'temperature' and measurement.value < 0
            then 'negative'
        else 'ok'
    end as quality_flag,
    readings.batch_id
from readings
cross join lateral (
    values
    {% for column in measurement_columns() %}
        ('{{ column }}', readings.{{ column }}){{ ',' if not loop.last }}
    {% endfor %}
) as measurement (pollutant_code, value)
where measurement.value is not null
