"""Draw the README charts from the marts: python scripts/make_charts.py"""

from pathlib import Path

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
        where pollutant_code = 'no2' and is_reliable and year >= 2004
        order by station_name, year
        """
    ).fetchall()
    stations = {}
    for name, year, mean in rows:
        stations.setdefault(name, []).append((year, float(mean)))

    highlights = {"Parson Street School": BLUE, "Colston Avenue": ORANGE}
    fig, ax = plt.subplots(figsize=(8, 4.4))
    for name, points in stations.items():
        # Leave a break in the line where a year is missing.
        means = dict(points)
        years = range(points[0][0], points[-1][0] + 1)
        points = [(year, means.get(year, float("nan"))) for year in years]
        focus = name in highlights
        ax.plot(
            *zip(*points, strict=True),
            color=highlights.get(name, GREY),
            linewidth=2.5 if focus else 1.5,
            marker="o",
            markersize=5 if focus else 3,
            zorder=3 if focus else 2,
        )
        if focus:
            ax.annotate(
                f"{name} {points[-1][1]:.0f}",
                points[-1],
                (8, 0),
                textcoords="offset points",
                va="center",
                weight="bold",
                annotation_clip=False,
            )
    ax.axhline(40, color=INK, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(2025.4, 40, "UK limit 40", va="center")
    ax.axhline(10, color=MUTED, linewidth=1, linestyle=(0, (1, 2)))
    ax.text(2025.4, 10, "WHO guideline 10", va="center", color=MUTED)
    ax.text(2015.3, 91, "Rupert Street", va="center", color=MUTED)
    ax.set_xticks(range(2005, 2026, 5))
    ax.set(xlim=(2003.6, 2025.3), ylim=(0, 110), ylabel="Annual mean NO2 (µg/m³)")
    ax.set_title("Bristol's NO2 has fallen, but Colston Avenue is still over the limit")
    fig.savefig(IMAGES / "annual_no2.png")


def brislington_error(conn):
    years, recorded, implied = zip(
        *conn.execute(
            """
            select year, recorded_no2, implied_no2 from marts.mart_nox_consistency
            where station_name = 'Brislington Depot' and year between 2002 and 2025
            order by year
            """
        ),
        strict=True,
    )
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(years, implied, color=ORANGE, linewidth=2.5)
    ax.plot(years, recorded, color=BLUE, linewidth=2.5)
    ax.text(2005, 39, "Implied by NOx and NO", weight="bold")
    ax.text(2005, 18, "Recorded", weight="bold")
    ax.set(ylim=(0, 45), ylabel="Annual mean NO2 (µg/m³)")
    ax.set_title("Brislington Depot's recorded NO2 looks too low until 2011")
    fig.savefig(IMAGES / "brislington_error.png")


if __name__ == "__main__":
    IMAGES.mkdir(parents=True, exist_ok=True)
    with psycopg.connect() as connection:
        annual_no2(connection)
        brislington_error(connection)
