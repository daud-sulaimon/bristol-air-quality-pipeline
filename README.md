# Bristol Air Quality Pipeline

[![CI](https://github.com/daud-sulaimon/bristol-air-quality-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/daud-sulaimon/bristol-air-quality-pipeline/actions/workflows/ci.yml)

**Is Bristol's air getting cleaner?** This pipeline turns 520,833 hourly readings from the council's
monitoring stations into tables that can answer that, and checks its answers against the council's own
published figures. It reproduces 50 of 54 official yearly averages exactly, and the other four to
within 1 µg/m³.

It can also collect new readings every hour from the council's live service.

**[Open the dashboard](https://daud-sulaimon.github.io/bristol-air-quality-pipeline/)**

**Python · PostgreSQL · dbt · Airflow · Docker · GitHub Actions**

![Annual NO2 by station against the UK limit](docs/images/annual_no2.png)

## What the data shows

- **Colston Avenue exceeded the UK limit for NO2 in every full year it was measured**, 2019 to
  2022. Even in 2020, with traffic cut by lockdowns, it averaged 45 µg/m³ against a limit of 40.
- **NO2 fell at 7 of 8 stations after the Clean Air Zone began** in November 2022, by 3% to 28%,
  comparing each hour with the same hour 52 weeks earlier. That shows what changed, not why: weather
  also differs between years.
- **Every station exceeded the WHO's NO2 guideline in every year** with enough data to judge.
- **Two stations stopped in the same hour**, on 25 May 2023. The same day, the export starts
  repeating rows and losing station IDs, which points to a change in the feed rather than two
  broken sensors.

These are the readings as published, and are not official compliance figures.

## Run it

You need Docker and `make`.

```bash
git clone https://github.com/daud-sulaimon/bristol-air-quality-pipeline.git
cd bristol-air-quality-pipeline
make demo      # load one month of real readings, then build and test every model
make live      # add the latest hour from the council
make build     # update the models
make psql      # look around, e.g. select * from marts.mart_station_gaps;
make airflow   # or run it hourly, at http://localhost:8080 (the login is printed in the output)
```

The demo month is May 2023, which includes the day the feed changed. One month is too short for
annual averages, so `mart_annual_compliance` marks those rows as not having enough data.

To load a longer export, put it in `data/` and run `make load FILE=data/your-file.csv`. It needs the
same columns as the sample. With 2015 to 2023 loaded, `python scripts/build_dashboard.py` rebuilds the
dashboard.

## How it works

```mermaid
flowchart LR
    csv[Historic CSV] --> load[bristol-air<br>Python]
    api[Council live API] -->|hourly| load
    load -->|COPY| raw[(raw)]
    raw --> staging[staging<br>find unusable rows]
    staging --> intermediate[intermediate<br>rank repeated readings]
    intermediate --> fact[fct_measurements]
    fact --> marts[reporting tables]
```

1. **Load.** Rows are copied into Postgres in bulk and added only if they are new. The full export
   loads in about 8 seconds on a two-core machine, and loading it again adds nothing.
2. **Clean.** dbt sets aside rows with no station or time, and keeps the latest copy of any reading
   that appears more than once. Nothing is deleted from `raw`.
3. **Model.** Readings become one row per station, hour and pollutant: about 2 million rows, updated
   incrementally.
4. **Check.** Every build runs 24 tests. They confirm that each raw row was used, replaced or rejected,
   that the incremental table matches what a full rebuild would give, and that yearly averages agree
   with the council's report.

| Table | What it answers |
|---|---|
| `fct_measurements` | Every measurement, in UTC and UK time, with a quality flag |
| `dim_stations` | Where each station is, and is it still reporting? |
| `mart_annual_compliance` | Which stations exceed the UK limit or the WHO guideline? |
| `mart_council_comparison` | Do our averages match the official ones? |
| `mart_clean_air_zone` | How did NO2 change once the Clean Air Zone began? |
| `mart_hourly_profile` | How does pollution change through the day? |
| `mart_station_gaps` | When did stations go quiet, and for how long? |
| `mart_load_quality` | What happened to every row in each load? |

For example, average PM2.5 around the morning rush in 2022:

```sql
select station_name, round((sum(mean_value * readings) / sum(readings))::numeric, 1) as mean_pm2_5
from marts.mart_hourly_profile
where pollutant_code = 'pm2_5' and year = 2022 and local_hour between 7 and 9
group by station_name;
```

![NO2 through the day at Colston Avenue, weekdays and weekends](docs/images/daily_profile.png)

![Stations by recording period](docs/images/station_coverage.png)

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
  lost.
- Airflow runs in a single container, which is fine for a laptop but not for production.
- The live service publishes six of the export's fifteen measurements, so temperature, humidity
  and the volatile particulates stop with the export.

## Credits

Data from [Bristol City Council](https://opendata.bristol.gov.uk/), including readings from Defra's
national network, used under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
The code is available under the [MIT licence](LICENSE). This project grew out of coursework for a data management module.
