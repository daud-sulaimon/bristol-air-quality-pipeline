import gzip
from datetime import UTC, datetime

import psycopg
import pytest

from bristol_air import load

HEADER = (
    "Date_Time,Site_ID,NOx,NO2,NO,PM10,O3,Temperature,ObjectId,ObjectId2,"
    "NVPM10,VPM10,NVPM2_5,PM2_5,VPM2_5,CO,RH,Pressure,SO2\n"
)
ROW_1 = "2022-01-20 08:00:00+00:00,501.0,1266.75,99.5,,,,,,1,,,,,,,,,\n"
ROW_2 = "2022-01-20 09:00:00+00:00,501.0,1000,90,,,,,,2,,,,,,,,,\n"


@pytest.fixture
def write_csv(tmp_path):
    def write(*rows, header=HEADER, name="readings.csv"):
        path = tmp_path / name
        path.write_text(header + "".join(rows))
        return path

    return write


def batches(conn):
    return conn.execute(
        "select status, rows_read, rows_inserted from raw.load_batches order by batch_id"
    ).fetchall()


def test_values_are_typed_and_blanks_become_null(conn, write_csv):
    assert load.load_csv(conn, write_csv(ROW_1)) == 1

    row = conn.execute(
        "select station_id, measured_at, nox, no2, no, source_object_id from raw.readings"
    ).fetchone()
    assert row == (501, datetime(2022, 1, 20, 8, tzinfo=UTC), 1266.75, 99.5, None, 1)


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


def test_gzipped_files_load(conn, tmp_path):
    path = tmp_path / "readings.csv.gz"
    path.write_bytes(gzip.compress((HEADER + ROW_1).encode()))
    assert load.load_csv(conn, path) == 1


@pytest.mark.parametrize(
    "header", [HEADER.replace("NOx,", ""), HEADER.replace("NOx,", "NOx,Benzene,")]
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
