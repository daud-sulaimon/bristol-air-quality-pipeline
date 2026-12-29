-- Annual means against the UK limit and the WHO guideline.
-- Years are in UTC, which matches the way the hours are recorded.
with annual as (
    select
        station_id,
        pollutant_code,
        extract(year from measured_at at time zone 'UTC')::int as year,
        avg(value) as annual_mean,
        count(*) as valid_hours,
        avg((quality_flag <> 'ok')::int) as flagged_share
    from {{ ref('fct_measurements') }}
    group by station_id, pollutant_code, year
),

with_capture as (
    select
        *,
        valid_hours / (24.0 * (make_date(year + 1, 1, 1) - make_date(year, 1, 1))) as data_capture
    from annual
)

select
    stations.station_name,
    with_capture.station_id,
    with_capture.pollutant_code,
    with_capture.year,
    round(with_capture.annual_mean::numeric, 1) as annual_mean,
    with_capture.valid_hours,
    round(with_capture.data_capture, 3) as data_capture,
    round(with_capture.flagged_share, 3) as flagged_share,
    with_capture.data_capture >= {{ var('min_annual_capture') }} as has_enough_data,
    pollutants.uk_annual_limit,
    pollutants.who_annual_guideline,
    -- Null, not false, when there is too little data to say.
    case
        when with_capture.data_capture >= {{ var('min_annual_capture') }}
            then with_capture.annual_mean > pollutants.uk_annual_limit
    end as exceeds_uk_limit,
    case
        when with_capture.data_capture >= {{ var('min_annual_capture') }}
            then with_capture.annual_mean > pollutants.who_annual_guideline
    end as exceeds_who_guideline
from with_capture
inner join {{ ref('stations') }} as stations using (station_id)
inner join {{ ref('pollutants') }} as pollutants using (pollutant_code)
where pollutants.uk_annual_limit is not null
