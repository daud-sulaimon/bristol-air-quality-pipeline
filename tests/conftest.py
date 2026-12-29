import os
import uuid

import psycopg
import pytest
from psycopg import sql

from bristol_air import load


@pytest.fixture
def conn(monkeypatch):
    """A connection to an empty, throwaway database."""
    if "PGHOST" not in os.environ:
        pytest.skip("set the PG* environment variables to run the database tests")
    name = sql.Identifier(f"test_{uuid.uuid4().hex[:12]}")
    with psycopg.connect(autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(name))
        monkeypatch.setenv("PGDATABASE", name.as_string(admin).strip('"'))
        try:
            with load.connect() as connection:
                load.init_db(connection)
                yield connection
        finally:
            admin.execute(sql.SQL("drop database {} with (force)").format(name))
