# Bristol Air Quality Pipeline

[![CI](https://github.com/daud-sulaimon/bristol-air-quality-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/daud-sulaimon/bristol-air-quality-pipeline/actions/workflows/ci.yml)

**Is Bristol's air getting cleaner?** This pipeline turns 1.6 million hourly readings from the
council's monitoring stations, 1998 to 2025, into tables that can answer that. It checks its answers
against the council's own reports, and it found an error in the official data along the way.

**[Open the dashboard](https://daud-sulaimon.github.io/bristol-air-quality-pipeline/)**

**Python · PostgreSQL · dbt · Airflow · Docker · GitHub Actions**

![Annual NO2 by station, with Parson Street School and Colston Avenue highlighted](docs/images/annual_no2.png)

## What it found

- **NO2 has more than halved since 2010** at Parson Street and Wells Road, two of the longest-running
  stations.
- **Colston Avenue has been over the UK limit in every full year it was measured**, 2019 to 2025. It
  averaged 49 µg/m³ in 2025, against a limit of 40.
- **Three years into the Clean Air Zone, NO2 is lower at all 8 stations**, by 7% to 24%. That shows
  what changed, not why: levels were already falling, and weather differs between years.
- **Ten years of official NO2 readings at Brislington Depot look wrong.** NOx is made of NO2 and NO, so
  the three have to add up. From 2001 to 2010 they don't: NO2 is too low by a factor of 1.533, the
  number used to convert NO. The mismatch ends on 1 January 2011.

![Recorded and implied NO2 at Brislington Depot](docs/images/brislington_error.png)

**How do I know the pipeline is right?** The council publishes its own yearly averages. Of the 60 that
can be compared, 56 match exactly and the rest are within 0.9 µg/m³. This check runs on every build.

These are not official compliance figures.

## Run it

You need Docker and `make`.

```bash
git clone https://github.com/daud-sulaimon/bristol-air-quality-pipeline.git
cd bristol-air-quality-pipeline
make demo      # load two months of real readings, then build and test every model
make history   # download and load everything since 1998 (a few minutes)
make live      # add the latest hour from the council
make build     # update the models
make psql      # look around, e.g. select * from marts.mart_nox_consistency;
make airflow   # or run it hourly, at http://localhost:8080 (the login is printed in the output)
```

The demo covers December 2024 and January 2025, which is too short for annual averages, so those rows
are marked as not having enough data. Use `make history` to see the results above.

## How it works

```mermaid
flowchart LR
    csv[Council history file] --> load[bristol-air<br>Python]
    api[Council live API] -->|hourly| load
    load -->|COPY| raw[(raw)]
    raw --> staging[staging<br>find unusable rows]
    staging --> intermediate[intermediate<br>choose the best version]
    intermediate --> fact[fct_measurements]
    fact --> marts[reporting tables]
```

1. **Load.** Rows are copied into Postgres in bulk and added only if they are new. All 1.6
   million load in about 25 seconds on a two-core machine, and loading them again adds nothing.
2. **Clean.** dbt sets aside rows with no station or time, and picks one version of any reading that
   appears more than once. The council's checked history beats a live reading. Nothing is deleted from `raw`.
3. **Model.** Readings become one row per station, hour and pollutant: about 4.7 million rows, updated
   incrementally.
4. **Check.** Every build runs 24 tests. They confirm that each raw row was used, replaced or rejected,
   that the incremental table matches what a full rebuild would give, and that yearly averages agree
   with the council's report.

| Table | What it answers |
|---|---|
| `fct_measurements` | Every measurement, in UTC and UK time, with a quality flag |
| `dim_stations` | Where each station is, and is it still reporting? |
| `mart_annual_compliance` | Which stations exceed the UK limit or the WHO guideline? |
| `mart_nox_consistency` | Do NO, NO2 and NOx agree with each other? |
| `mart_council_comparison` | Do our averages match the official ones? |
| `mart_clean_air_zone` | How did NO2 change once the Clean Air Zone began? |
| `mart_hourly_profile` | How does pollution change through the day? |
| `mart_station_gaps` | When did stations go quiet, and for how long? |
| `mart_load_quality` | What happened to every row in each load? |

For example, average PM2.5 around the morning rush in 2025:

```sql
select station_name, round((sum(mean_value * readings) / sum(readings))::numeric, 1) as mean_pm2_5
from marts.mart_hourly_profile
where pollutant_code = 'pm2_5' and year = 2025 and local_hour between 7 and 9
group by station_name;
```

## Read more

- [Design decisions](docs/decisions.md): why Postgres and not MongoDB, why negative values stay, and
  other choices
- [Data quality](docs/data-quality.md): what is wrong with the data and how it is handled

## Working on it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,charts]"
docker compose up -d postgres
cp .env.example .env && set -a && source .env && set +a
make test
```

CI runs the same checks, builds the models twice from the sample, and tests the Docker setup.

## Limits

- The live service only offers the latest hour. If the pipeline is down for an hour, that hour is
  lost until the council's next history file.
- Live readings are provisional. The council checks and corrects them later, so recent figures can
  change.
- Airflow runs in a single container, which is fine for a laptop but not for production.
- The history file has almost no 2024 data for St Pauls and Temple Way.

## Credits

Data from [Bristol City Council](https://opendata.bristol.gov.uk/), including readings from Defra's
national network, used under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
The code is available under the [MIT licence](LICENSE). This project grew out of coursework for a data management module.
