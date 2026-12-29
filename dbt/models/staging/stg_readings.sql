-- One row per raw reading, with a reason if it cannot be used.
select
    row_hash,
    batch_id,
    source,
    source_object_id,
    station_id,
    measured_at,
    {% for column in measurement_columns() %}
    {{ column }},
    {% endfor %}
    case
        when station_id is null then 'missing_station'
        when measured_at is null then 'missing_time'
    end as reject_reason
from {{ source('raw', 'readings') }}
