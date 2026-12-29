# Data quality

Counts are for the full export: 520,833 rows, 1 January 2015 to 22 October 2023.

| Problem | How much | What happens |
|---|---|---|
| Rows with no station ID, all at 15:00 on 25 May 2023 | 9 rows | Rejected in staging |
| The same station and hour repeated, all from 25 May 2023 on | 507 extra rows | The latest copy is used |
| Rows with no measurements at all | 21,332 rows | They add nothing to `fct_measurements` |
| CO, SO2 and pressure | Always empty | Kept in the schema in case they appear |
| NOx does not equal NO2 plus NO | 1,347 hours, mostly Rupert Street and Fishponds Road in 2015 | Flagged `nox_mismatch` |
| PM2.5 higher than PM10 at St Pauls | 5,984 hours, 9% of those with both | Flagged `pm_mismatch` |
| Other values below zero | 5,687 measurements | Flagged `negative` |
| Gaps of more than 24 hours, including stations that stopped | 98 | Listed in `mart_station_gaps` |

## Why the latest copy of a repeated reading is safe to use

Where copies of a reading differ, the pollutant values are identical. The only difference is that
humidity at Parson Street School is missing from the earlier copy and filled in later. No repeated
readings contradict each other.

## Things to know before using the data

- **Rupert Street in 2015 averaged 91 µg/m³ of NO2**, over twice the UK limit. 9% of its hours are
  flagged, so treat that figure with care.
- **Temperatures at St Pauls and Temple Way are the same 92% of the time**, so they probably come
  from one sensor. Do not count them as two measurements.
- **The live service can look healthy when it is not.** In December 2026 it still listed St Pauls and
  Temple Way with readings from September 2024, and listed Parson Street School twice, once empty.
  `dim_stations.is_reporting` catches the first problem and staging handles the second.
