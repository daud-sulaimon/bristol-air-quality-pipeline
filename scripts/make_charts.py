"""Draw the README charts from the marts: python scripts/make_charts.py"""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import psycopg

IMAGES = Path(__file__).parent.parent / "docs" / "images"
BLUE, ORANGE, GREY, INK, MUTED = "#257de0", "#f47230", "#c9c9c9", "#191919", "#666666"

plt.rcParams.update(
    {
        "font.size": 10,
        "text.color": INK,
        "axes.edgecolor": GREY,
        "axes.labelcolor": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlelocation": "left",
        "axes.titleweight": "bold",
        "axes.titlepad": 14,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
    }
)


def annual_no2(conn):
    rows = conn.execute(
        """
        select station_name, year, annual_mean from marts.mart_annual_compliance
        where pollutant_code = 'no2' and has_enough_data order by station_name, year
        """
    ).fetchall()
    stations = {}
    for name, year, mean in rows:
        stations.setdefault(name, []).append((year, float(mean)))

    fig, ax = plt.subplots(figsize=(8, 4.2))
    for name, points in stations.items():
        focus = name == "Colston Avenue"
        ax.plot(
            *zip(*points, strict=True),
            color=BLUE if focus else GREY,
            linewidth=2,
            marker="o",
            markersize=6 if focus else 4,
            zorder=3 if focus else 2,
        )
    ax.axhline(40, color=INK, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(2023.35, 40, "UK limit\n40", va="center", fontsize=9)
    ax.axhline(10, color=MUTED, linewidth=1, linestyle=(0, (1, 2)))
    ax.text(2023.35, 10, "WHO guideline\n10", va="center", fontsize=9, color=MUTED)
    for year, mean in stations["Colston Avenue"]:
        ax.annotate(f"{mean:.0f}", (year, mean), (0, 8), textcoords="offset points", ha="center")
    ax.text(2022.15, 65, "Colston Avenue", va="center", weight="bold")
    [(year, mean)] = stations["Rupert Street"]
    ax.annotate("Rupert Street", (year, mean), (8, -3), textcoords="offset points", color=MUTED)
    ax.text(2016, 18, "Other stations", color=MUTED)
    ax.set(xlim=(2014.7, 2023.3), ylim=(0, 100), ylabel="Annual mean NO2 (µg/m³)")
    ax.set_title("Colston Avenue has broken the NO2 limit every full year it was measured")
    fig.savefig(IMAGES / "annual_no2.png")


def daily_profile(conn):
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for is_weekend, label, color in ((False, "Weekdays", BLUE), (True, "Weekends", ORANGE)):
        hours, means = zip(
            *conn.execute(
                """
                select local_hour, mean_value from marts.mart_hourly_profile
                where station_name = 'Colston Avenue' and pollutant_code = 'no2'
                    and year = 2022 and is_weekend = %s
                order by local_hour
                """,
                (is_weekend,),
            ),
            strict=True,
        )
        ax.plot(hours, means, color=color, linewidth=2)
        ax.annotate(label, (13, means[13]), (0, -16), textcoords="offset points", weight="bold")
    ax.set(xlim=(0, 23), ylabel="Mean NO2 (µg/m³)", xlabel="Hour of the day (UK time)")
    ax.set_ylim(bottom=0)
    ax.set_xticks(range(0, 24, 3), [f"{hour:02}:00" for hour in range(0, 24, 3)])
    ax.set_title("NO2 follows the working day (Colston Avenue, 2022)")
    fig.savefig(IMAGES / "daily_profile.png")


def station_coverage(conn):
    stations = conn.execute(
        """
        select station_id, station_name, first_measured_at, last_measured_at
        from marts.dim_stations where first_measured_at is not null
        order by last_measured_at, first_measured_at desc
        """
    ).fetchall()
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for position, (station_id, _, first, last) in enumerate(stations):
        ax.barh(position, last - first, left=first, height=0.5, color=BLUE)
        gaps = conn.execute(
            """
            select last_reading_at, next_reading_at - last_reading_at from marts.mart_station_gaps
            where station_id = %s and not is_ongoing
            """,
            (station_id,),
        )
        for start, length in gaps:
            ax.barh(position, length, left=start, height=0.5, color="white")
    ax.set_yticks(range(len(stations)), [name for _, name, *_ in stations])
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_title("When each station was recording (white: gaps over 24 hours)")
    fig.savefig(IMAGES / "station_coverage.png")


if __name__ == "__main__":
    IMAGES.mkdir(parents=True, exist_ok=True)
    with psycopg.connect() as connection:
        annual_no2(connection)
        daily_profile(connection)
        station_coverage(connection)
