"""Write docs/index.html from the marts: python scripts/build_dashboard.py

The page holds its own data, so it can be hosted anywhere without a database.
"""

import json
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).parent.parent


def collect(conn) -> dict:
    def query(sql: str) -> list[dict]:
        return conn.execute(sql).fetchall()

    pollutants = query("""
        select pollutant_code as code, uk_annual_limit::float as uk,
            who_annual_guideline::float as who
        from reference.pollutants where uk_annual_limit is not null
        order by pollutant_code
    """)
    labels = {"no2": "NO2", "pm10": "PM10", "pm2_5": "PM2.5"}
    for pollutant in pollutants:
        pollutant["label"] = labels[pollutant["code"]]

    annual = query("""
        select station_name as station, pollutant_code as pollutant, year,
            annual_mean::float as mean
        from marts.mart_annual_compliance where has_enough_data
        order by station_name, year
    """)
    daily = query("""
        select station_name as station, is_weekend as weekend, local_hour as hour,
            round(mean_value::numeric, 1)::float as mean
        from marts.mart_hourly_profile where pollutant_code = 'no2' and year = 2022
        order by station_name, is_weekend, local_hour
    """)
    zone = query("""
        select station_name as station, round(mean_before::numeric, 1)::float as before,
            round(mean_after::numeric, 1)::float as after,
            round(percent_change::numeric, 1)::float as change
        from marts.mart_clean_air_zone
    """)
    comparison = query("""
        select station_name, pollutant_code, year, published_mean::float as published,
            our_mean::float as ours, difference
        from marts.mart_council_comparison order by station_name, pollutant_code, year
    """)
    differences = [row for row in comparison if row["difference"] != 0]

    # A station's recording periods are its lifetime, split at each gap.
    coverage = []
    for station in query("""
        select station_id, station_name, first_measured_at, last_measured_at
        from marts.dim_stations where first_measured_at is not null
        order by last_measured_at desc, first_measured_at, station_name
    """):
        gaps = conn.execute(
            """
            select last_reading_at, next_reading_at from marts.mart_station_gaps
            where station_id = %s and not is_ongoing order by last_reading_at
            """,
            (station["station_id"],),
        ).fetchall()
        starts = [station["first_measured_at"], *(gap["next_reading_at"] for gap in gaps)]
        ends = [*(gap["last_reading_at"] for gap in gaps), station["last_measured_at"]]
        periods = [
            [start.isoformat(), end.isoformat()] for start, end in zip(starts, ends, strict=True)
        ]
        coverage.append({"station": station["station_name"], "periods": periods})

    [totals] = query("""
        select (select sum(raw_rows) from marts.mart_load_quality) as readings,
            min(first_measured_at) as first, max(last_measured_at) as last
        from marts.dim_stations
    """)
    exact = len(comparison) - len(differences)
    improved = sum(row["change"] < 0 for row in zone)
    colston = next(
        row["mean"]
        for row in annual
        if (row["station"], row["pollutant"], row["year"]) == ("Colston Avenue", "no2", 2022)
    )

    return {
        "period": f"{totals['first']:%B %Y} to {totals['last']:%B %Y}",
        "firstYear": totals["first"].year,
        "lastYear": totals["last"].year,
        "facts": [
            {"value": f"{totals['readings']:,}", "label": "hourly records processed"},
            {
                "value": f"{exact} of {len(comparison)}",
                "label": "official yearly averages reproduced exactly",
            },
            {
                "value": f"{improved} of {len(zone)}",
                "label": "stations with less NO2 after the Clean Air Zone began",
            },
            {
                "value": f"{colston:.0f} µg/m³",
                "label": "NO2 at Colston Avenue in 2022. The limit is 40",
            },
        ],
        "check": (
            f"The council publishes its own yearly averages. Of the {len(comparison)} that can be"
            f" compared, this pipeline reproduces {exact} exactly. The rest are within"
            f" {max(abs(row['difference']) for row in differences):.1f} µg/m³. The pipeline repeats"
            " this check every time it runs, and stops if a figure moves further away than that."
        ),
        "differences": [
            [
                f"{row['station_name']}, {labels[row['pollutant_code']]}",
                row["year"],
                row["published"],
                row["ours"],
            ]
            for row in differences
        ],
        "pollutants": pollutants,
        "annual": annual,
        "daily": daily,
        "zone": zone,
        "coverage": coverage,
    }


if __name__ == "__main__":
    with psycopg.connect(row_factory=dict_row, options="-c timezone=UTC") as connection:
        data = collect(connection)
    # "</" inside a script tag could end it early.
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    template = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
    page = template.replace("__DATA__", payload)
    (ROOT / "docs" / "index.html").write_text(page, encoding="utf-8")
