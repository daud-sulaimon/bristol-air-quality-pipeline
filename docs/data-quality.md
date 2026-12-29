# Data quality

Counts are for the council's history file: 1,633,899 rows, 1998 to 2025.

| Problem | How much | What happens |
|---|---|---|
| Midnight written as `24:00` of the day before | 8,034 rows, from the end of 2022 | Read as 00:00 the next day |
| Notes in number columns: `No data`, `NoData`, `InVld`, `RS232` | 4,367 values | Loaded as null. Any other text stops the load |
| A second date style, with seconds | 17,520 rows, two stations in 2025 | Both styles are read |
| Rows with no measurements at all | 134,421 rows | They add nothing to `fct_measurements` |
| The same station and hour twice, once empty | 1 row | The row with values is used |
| NO2 and NO do not add up to NOx | 120,305 hours | Flagged `nox_mismatch` |
| PM2.5 higher than PM10 | 1,911 hours | Flagged `pm_mismatch` |
| Other values below zero | 1,700 measurements | Flagged `negative` |

Despite its name, `ContinuousAirQuality1993-2025.zip` starts in January 1998.

## Brislington Depot, 2001 to 2010

NOx is reported as NO2 plus NO × 1.533, where 1.533 (46 ÷ 30) converts NO to its NO2 equivalent. At
Brislington Depot from 2001 to 2010 that does not hold, but this does, for at least 99% of hours above
20 µg/m³:

> NOx = 1.533 × NO2 + 1.533 × NO

So the recorded NO2 looks 1.533 times too low, as if a conversion had been applied to the wrong column.
On 1 January 2011 the normal relationship returns and the yearly NO2 average jumps from 24.2 to 34.5.
The NO2 implied by the other two columns barely moves: 37.2, then 34.6.

This is an inference from the numbers. The council has not confirmed it.

## Bath Road, 2005 to 2013

Here NOx is the plain sum of NO2 and NO, without the conversion. NOx is the likely fault and NO2 may be
fine, but the data alone cannot settle it, so those years are not judged either.

## Things to know before using the data

- **2024 is almost empty for St Pauls and Temple Way** in the history file, although the council's 2025
  report has averages for them.
- **PM10 has long gaps.** Most of it is from before 2013 and from 2025.
- **The live service can look healthy when it is not.** In December 2026 it still listed St Pauls and
  Temple Way with readings from September 2024, and listed Parson Street School twice, once empty.
  `dim_stations.is_reporting` catches the first problem and staging handles the second.
