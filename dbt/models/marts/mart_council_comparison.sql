select
    ours.station_name,
    published.station_id,
    published.pollutant_code,
    published.year,
    published.published_mean,
    ours.annual_mean as our_mean,
    ours.annual_mean - published.published_mean as difference
from {{ ref('council_annual_means') }} as published
inner join {{ ref('mart_annual_compliance') }} as ours
    using (station_id, pollutant_code, year)
where ours.has_enough_data
