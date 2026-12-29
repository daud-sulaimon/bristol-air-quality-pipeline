# Bristol Air Quality Pipeline

[![CI](https://github.com/daud-sulaimon/bristol-air-quality-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/daud-sulaimon/bristol-air-quality-pipeline/actions/workflows/ci.yml)

Turns Bristol City Council's hourly air quality readings into tested tables that answer questions
such as *which streets break the legal limit?* and *which sensors have gone quiet?*

It loads a historic export of 520,833 readings from 10 stations (2015 to 2023), and collects new
readings every hour from the council's live service.

**Python · PostgreSQL · dbt · Airflow · Docker · GitHub Actions**

![Annual NO2 by station against the UK limit](docs/images/annual_no2.png)

## What the data shows

- **Colston Avenue exceeded the UK limit for NO2 in every full year it was measured**, 2019 to
  2022. Even in 2020, with traffic cut by lockdowns, it averaged 45 µg/m³ against a limit of 40.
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

For the full history, download the continuous data from
[Open Data Bristol](https://opendata.bristol.gov.uk/), put it in `data/` and run
`make load FILE=data/your-file.csv`. It needs the same columns as the sample.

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
4. **Check.** Every build runs 22 tests. One confirms that each raw row was used, replaced or
   rejected. Another confirms that the incremental table matches what a full rebuild would give.

| Table | What it answers |
|---|---|
| `fct_measurements` | Every measurement, in UTC and UK time, with a quality flag |
| `dim_stations` | Where each station is, and is it still reporting? |
| `mart_annual_compliance` | Which stations exceed the UK limit or the WHO guideline? |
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
national network. The code is available under the [MIT licence](LICENSE), which does not cover the
data. This project grew out of coursework for a data management module.
