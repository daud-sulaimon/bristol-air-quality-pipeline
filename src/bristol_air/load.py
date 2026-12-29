"""Load readings into the raw schema.

Every load follows the same path: COPY text into a temporary table, let Postgres cast it, then
insert only rows whose hash is new. Running a load twice therefore changes nothing.
"""

import csv
import gzip
import hashlib
import logging
from collections.abc import Callable, Iterable
from importlib import resources
from pathlib import Path

import psycopg
from psycopg import sql

log = logging.getLogger(__name__)

MEASUREMENTS = (
    "nox", "no2", "no", "pm10", "pm2_5", "nvpm10", "nvpm2_5", "vpm10", "vpm2_5",
    "o3", "temperature", "rh", "co", "so2", "pressure",
)  # fmt: skip

# Column names in the council's CSV export -> names used in the database.
CSV_COLUMNS = {
    "Date_Time": "measured_at",
    "Site_ID": "station_id",
    "NOx": "nox",
    "NO2": "no2",
    "NO": "no",
    "PM10": "pm10",
    "PM2_5": "pm2_5",
    "NVPM10": "nvpm10",
    "NVPM2_5": "nvpm2_5",
    "VPM10": "vpm10",
    "VPM2_5": "vpm2_5",
    "O3": "o3",
    "Temperature": "temperature",
    "RH": "rh",
    "CO": "co",
    "SO2": "so2",
    "Pressure": "pressure",
    "ObjectId": "unused_object_id",  # empty in every row of the export
    "ObjectId2": "source_object_id",
}

COLUMN_TYPES = {
    "source_object_id": "bigint",
    "station_id": "numeric::integer",  # the export writes station 501 as "501.0"
    "measured_at": "timestamptz",
    **dict.fromkeys(MEASUREMENTS, "double precision"),
}

LOAD_LOCK = 7_203_501  # any constant: stops two loads from running at the same time


class SchemaError(ValueError):
    """The incoming data does not have the columns we expect."""


def connect() -> psycopg.Connection:
    """Connect using the standard PGHOST, PGUSER, PGPASSWORD... environment variables."""
    # UTC matters: it decides how timestamps without an offset are read, and how they are hashed.
    return psycopg.connect(options="-c timezone=UTC", autocommit=True)


def init_db(conn: psycopg.Connection) -> None:
    conn.execute(resources.files("bristol_air").joinpath("schema.sql").read_text())


def load_csv(conn: psycopg.Connection, path: Path, force: bool = False) -> int:
    """Load a CSV export (.csv or .csv.gz). Returns the number of new rows."""
    content_hash = _file_hash(path)
    if not force and _already_loaded(conn, content_hash):
        log.info("%s is already loaded, skipping", path.name)
        return 0

    columns = _read_header(path)

    def copy_file(cur: psycopg.Cursor) -> None:
        statement = sql.SQL("copy incoming ({}) from stdin with (format csv, header true)").format(
            sql.SQL(", ").join(map(sql.Identifier, columns))
        )
        with _open(path) as file, cur.copy(statement) as copy:
            while chunk := file.read(1 << 20):
                copy.write(chunk)

    return _load(conn, "historic_csv", path.name, content_hash, copy_file)


def load_records(conn: psycopg.Connection, records: Iterable[dict], source_name: str) -> int:
    """Load readings fetched from the live API. Returns the number of new rows."""
    columns = ("station_id", "measured_at", *MEASUREMENTS)
    rows = [tuple(record.get(column) for column in columns) for record in records]
    content_hash = hashlib.sha256(repr(rows).encode()).hexdigest()

    def copy_rows(cur: psycopg.Cursor) -> None:
        statement = sql.SQL("copy incoming ({}) from stdin").format(
            sql.SQL(", ").join(map(sql.Identifier, columns))
        )
        with cur.copy(statement) as copy:
            for row in rows:
                copy.write_row(row)

    return _load(conn, "live_api", source_name, content_hash, copy_rows)


def _load(
    conn: psycopg.Connection,
    source: str,
    source_name: str,
    content_hash: str,
    copy_into_incoming: Callable[[psycopg.Cursor], None],
) -> int:
    # The batch row is committed first, so a failed load still leaves a record of what happened.
    batch_id = conn.execute(
        "insert into raw.load_batches (source, source_name, content_hash)"
        " values (%s, %s, %s) returning batch_id",
        (source, source_name, content_hash),
    ).fetchone()[0]

    try:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("select pg_advisory_xact_lock(%s)", (LOAD_LOCK,))
            cur.execute(_create_incoming())
            copy_into_incoming(cur)
            rows_read = cur.execute("select count(*) from incoming").fetchone()[0]
            cur.execute(_insert_new_rows(), {"batch_id": batch_id, "source": source})
            rows_inserted = cur.rowcount
            cur.execute(
                "update raw.load_batches set status = 'succeeded', rows_read = %s,"
                " rows_inserted = %s, finished_at = clock_timestamp() where batch_id = %s",
                (rows_read, rows_inserted, batch_id),
            )
    except Exception as error:
        conn.execute(
            "update raw.load_batches set status = 'failed', error = %s,"
            " finished_at = clock_timestamp() where batch_id = %s",
            (str(error), batch_id),
        )
        raise

    # Give the planner fresh statistics; without them the first dbt run can pick very slow plans.
    conn.execute("analyze raw.readings")
    log.info("batch %s: read %s rows, added %s", batch_id, rows_read, rows_inserted)
    return rows_inserted


def _create_incoming() -> str:
    columns = ", ".join(f'"{name}" text' for name in (*COLUMN_TYPES, "unused_object_id"))
    return f"create temporary table incoming ({columns}) on commit drop"


def _insert_new_rows() -> str:
    names = ", ".join(f'"{name}"' for name in COLUMN_TYPES)
    casts = ", ".join(f'"{name}"::{kind} as "{name}"' for name, kind in COLUMN_TYPES.items())
    return f"""
        insert into raw.readings (row_hash, batch_id, source, {names})
        select md5(%(source)s || row({names})::text), %(batch_id)s, %(source)s, {names}
        from (select {casts} from incoming) as typed
        on conflict (row_hash) do nothing
    """


def _read_header(path: Path) -> list[str]:
    with _open(path) as file:
        header = next(csv.reader([file.readline().decode("utf-8-sig")]), [])
    missing = CSV_COLUMNS.keys() - set(header) - {"ObjectId"}
    unknown = set(header) - CSV_COLUMNS.keys()
    if missing or unknown:
        raise SchemaError(
            f"{path.name}: missing columns {sorted(missing)}, unknown columns {sorted(unknown)}"
        )
    return [CSV_COLUMNS[name] for name in header]


def _already_loaded(conn: psycopg.Connection, content_hash: str) -> bool:
    return conn.execute(
        "select exists (select from raw.load_batches"
        " where content_hash = %s and status = 'succeeded')",
        (content_hash,),
    ).fetchone()[0]


def _file_hash(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _open(path: Path):
    return gzip.open(path, "rb") if path.suffix == ".gz" else path.open("rb")
