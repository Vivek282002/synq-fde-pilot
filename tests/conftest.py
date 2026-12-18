"""Integration tests use real Postgres; isolate each case in a random schema."""
import os
from secrets import token_urlsafe
from uuid import uuid4
import pytest
from dotenv import load_dotenv
from psycopg import sql
from psycopg.conninfo import make_conninfo
from fastapi.testclient import TestClient
from app.config import Settings, IDENTITIES
from app.database import connect
from app.main import create_app
from scripts.migrate import migrate

@pytest.fixture
def db_url():
    load_dotenv()
    base = os.getenv("TEST_DATABASE_URL")
    if not base:
        pytest.fail("Set TEST_DATABASE_URL to a disposable real PostgreSQL database")
    schema = "test_" + uuid4().hex
    with connect(base) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    scoped = make_conninfo(base, options=f"-csearch_path={schema}")
    try:
        migrate(scoped)
        yield scoped
    finally:
        with connect(base) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

@pytest.fixture
def api(db_url):
    settings = Settings(db_url, {name: token_urlsafe(32) for name in IDENTITIES})
    with TestClient(create_app(settings)) as client:
        yield client, settings.tokens
