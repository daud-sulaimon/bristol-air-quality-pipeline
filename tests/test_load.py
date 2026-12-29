import zipfile
from datetime import UTC, datetime

import psycopg
import pytest

from bristol_air import load

HEADER = "SITE_ID,LOCATION,EASTING,NORTHING,DATE_TIME,NO,NOX,NO2,PM2_5,PM10\r\n"
PLACE = "501,Colston Avenue,358640,173090"
ROW_1 = f"{PLACE},20/01/2022 08:00,,1266.75,99.5,,\r\n"
ROW_2 = f"{PLACE},20/01/2022 09:00,,1000,90,,\r\n"


@pytest.fixture
def write_csv(tmp_path):
    def write(*rows, header=HEADER, name="readings.csv"):
        path = tmp_path / name
        path.write_text("\ufeff" + header + "".join(rows), encoding="utf-8")
        return path

    return write


def batches(conn):
    return conn.execute(
        "select status, rows_read, rows_inserted from raw.load_batches order by batch_id"
    ).fetchall()


def test_values_are_typed_and_blanks_become_null(conn, write_csv):
    assert load.load_csv(conn, write_csv(ROW_1)) == 1

    row = conn.execute("select station_id, measured_at, nox, no2, no from raw.readings").fetchone()
    assert row == (501, datetime(2022, 1, 20, 8, tzinfo=UTC), 1266.75, 99.5, None)


def test_loading_the_same_file_twice_adds_nothing(conn, write_csv):
    path = write_csv(ROW_1, ROW_2)
    assert load.load_csv(conn, path) == 2
    assert load.load_csv(conn, path) == 0
    assert len(batches(conn)) == 1  # the second run was skipped altogether

    assert load.load_csv(conn, path, force=True) == 0
    assert batches(conn)[-1] == ("succeeded", 2, 0)


def test_a_longer_export_only_adds_its_new_rows(conn, write_csv):
    load.load_csv(conn, write_csv(ROW_1, name="january.csv"))
    assert load.load_csv(conn, write_csv(ROW_1, ROW_2, name="february.csv")) == 1


def test_zipped_files_load(conn, write_csv, tmp_path):
    path = tmp_path / "readings.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.write(write_csv(ROW_1), "readings.csv")
    assert load.load_csv(conn, path) == 1


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("02/01/2023 03:00", datetime(2023, 1, 2, 3, tzinfo=UTC)),  # the day comes first
        ("31/12/2022 24:00", datetime(2023, 1, 1, 0, tzinfo=UTC)),  # used from 2023
        ("01/07/2025 00:00:00", datetime(2025, 7, 1, 0, tzinfo=UTC)),  # national sites, 2025
    ],
)
def test_every_date_style_in_the_file_is_understood(conn, write_csv, written, expected):
    load.load_csv(conn, write_csv(ROW_1.replace("20/01/2022 08:00", written)))
    assert conn.execute("select measured_at from raw.readings").fetchone() == (expected,)


def test_known_notes_in_number_columns_become_null(conn, write_csv):
    load.load_csv(conn, write_csv(ROW_1.replace(",,\r\n", ",InVld,No data\r\n")))
    assert conn.execute("select no2, pm2_5, pm10 from raw.readings").fetchone() == (
        99.5,
        None,
        None,
    )


@pytest.mark.parametrize(
    "header", [HEADER.replace("NOX,", ""), HEADER.replace("NOX,", "NOX,BENZENE,")]
)
def test_changed_columns_are_refused(conn, write_csv, header):
    with pytest.raises(load.SchemaError):
        load.load_csv(conn, write_csv(header=header))


def test_a_bad_value_rolls_back_the_load_and_records_why(conn, write_csv):
    path = write_csv(ROW_1, ROW_2.replace("1000", "n/a"))
    with pytest.raises(psycopg.errors.InvalidTextRepresentation):
        load.load_csv(conn, path)

    assert conn.execute("select count(*) from raw.readings").fetchone() == (0,)
    status, error = conn.execute("select status, error from raw.load_batches").fetchone()
    assert status == "failed"
    assert "n/a" in error


def test_live_readings_are_not_repeated_until_they_change(conn):
    reading = {"station_id": 501, "measured_at": datetime(2026, 12, 29, 14, tzinfo=UTC), "no2": 35}
    assert load.load_records(conn, [reading], "api") == 1
    assert load.load_records(conn, [reading], "api") == 0
    assert load.load_records(conn, [reading | {"no2": 36}], "api") == 1
