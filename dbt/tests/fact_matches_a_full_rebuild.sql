-- Fails if incremental runs have drifted from what the raw data says the table should hold.
with expected as (
    select
        sum(measurements) as measurements,
        sum(measurements * batch_id) as batch_checksum
    from (
        select batch_id, num_nonnulls({{ measurement_columns() | join(', ') }}) as measurements
        from {{ ref('int_readings_ranked') }}
        where version_rank = 1
    ) as readings
),

actual as (
    select count(*) as measurements, sum(batch_id) as batch_checksum
    from {{ ref('fct_measurements') }}
)

select *
from expected
cross join actual
where expected.measurements <> actual.measurements
    or expected.batch_checksum <> actual.batch_checksum
