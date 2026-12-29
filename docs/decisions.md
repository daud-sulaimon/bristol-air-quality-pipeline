# Design decisions

## PostgreSQL, not MongoDB

An earlier version of this project stored one station in MongoDB. Every reading has the same fields,
and the questions are about filtering by date, averaging and joining to stations, which is what a
relational database is for. Postgres handles missing values with nulls, and the stations table is so
small that joining to it costs almost nothing. A document store would make sense if the sources
returned deeply nested data that kept changing shape.

## Keep the raw data, clean it in SQL

The loader does as little as possible: check the columns, convert types, skip rows already held. All
cleaning is in dbt, so a rule can be changed and the tables rebuilt without fetching anything again.
That matters here because the live service cannot be asked for old readings.

## Identify rows by a hash of their contents

The export has an ID for each row, but the live service does not. Hashing the row works for both. It
makes loads safe to repeat, and a corrected value arrives as a new row next to the old one.

The hash depends on how Postgres writes timestamps as text, so the loader always connects in UTC.

## Replace whole station-hours

`fct_measurements` is updated by station and hour, not by individual pollutant. If a correction
removes a value, for example a faulty PM10 reading, updating by pollutant would leave the old value
behind.

## Flag suspicious values, don't remove them

Instruments drift slightly around zero, so very clean air can read as −1. Dropping negatives while
keeping the equally wrong small positives would push averages up. `quality_flag` lets each analysis
decide.

## Require 75% of the year before judging it

An average from a few winter months says little about a year. UK local authorities adjust annual
means when less than 75% of the hours are valid. This project does not make that adjustment, so it
leaves the verdict blank instead.

## UK time for daily patterns, UTC for everything else

Readings are recorded in UTC. Traffic follows the clock, so for half the year 08:00 on the street is
07:00 in the data. The data backs this up: in UTC, the weekday NOx peak comes an hour earlier in
summer than in winter.

## Check against figures someone else published

Tests written from the same assumptions as the code can agree with it and still be wrong. The
council's annual report gives an independent answer, so its averages are stored as a seed and compared
on every build. The build fails if any average is more than 1 µg/m³ away. Two figures for Temple Way
in 2021 account for the largest differences and may be typing errors in the report.

## Compare the Clean Air Zone year with matched hours

A simple before-and-after average misleads. St Pauls stopped reporting in May 2023, so its "after"
period is mostly winter, when pollution is higher: NO2 appears to rise 21%. Pairing each hour with the
one 52 weeks earlier compares like with like, and the rise is 4%.

## A dashboard with its data inside

The page is one HTML file built from the marts. It costs nothing to host, cannot be broken by a
database being down, and shows a fixed snapshot rather than live figures.
