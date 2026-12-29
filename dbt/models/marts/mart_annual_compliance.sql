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
),

judged as (
    select
        *,
        data_capture >= {{ var('min_annual_capture') }} as has_enough_data,
        data_capture >= {{ var('min_annual_capture') }}
            and flagged_share <= {{ var('max_flagged_share') }} as is_reliable
    from with_capture
)

select
    stations.station_name,
    judged.station_id,
    judged.pollutant_code,
    judged.year,
    round(judged.annual_mean::numeric, 1) as annual_mean,
    judged.valid_hours,
    round(judged.data_capture, 3) as data_capture,
    round(judged.flagged_share, 3) as flagged_share,
    judged.has_enough_data,
    judged.is_reliable,
    pollutants.uk_annual_limit,
    pollutants.who_annual_guideline,
    -- Null, not false, when the year cannot be judged.
    case when judged.is_reliable then judged.annual_mean > pollutants.uk_annual_limit end
        as exceeds_uk_limit,
    case when judged.is_reliable then judged.annual_mean > pollutants.who_annual_guideline end
        as exceeds_who_guideline
from judged
inner join {{ ref('stations') }} as stations using (station_id)
inner join {{ ref('pollutants') }} as pollutants using (pollutant_code)
where pollutants.uk_annual_limit is not null
