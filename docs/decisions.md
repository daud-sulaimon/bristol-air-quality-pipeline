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
