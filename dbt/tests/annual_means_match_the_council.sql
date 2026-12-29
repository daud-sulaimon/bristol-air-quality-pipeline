-- Fails if any annual mean is more than 1 microgram per cubic metre from the published figure.
select *
from {{ ref('mart_council_comparison') }}
where abs(difference) > 1
