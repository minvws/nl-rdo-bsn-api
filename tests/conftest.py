import pytest
from pathlib import Path
from bsn_to_name.appfactory import create_app
from bsn_to_name import database


@pytest.fixture
def test_config():
    # Creates a config that looks like a normal user.

    return {
        "use_fake_sbvz_data": True,
        "bsn_lookup_key": "secrets/zkvi.priv",
        "db_name": "test_monster",
        "dossier_static_salt": "MC4CAQAwBQYDK2VuBCIEIJBNZ8Nn6jeOTsbbLVi9aQwifw9J",
    }


@pytest.fixture
def client(test_config):
    app = create_app(
        {
            "access_token": "test_access_token__test_access_token__test_access_token__test_access_token",
            "use_fake_sbvz_data": test_config["use_fake_sbvz_data"],
            "bsn_lookup_key": test_config["bsn_lookup_key"],
            "db_name": test_config["db_name"],
        }
    )
    with app.test_client() as client:
        yield client


@pytest.fixture
def test_db(test_config):
    connection = database.connect(
        database_name="postgres", user="postgres", password="postgres"
    )
    with connection.cursor() as curs:
        # Force close all connections so that tests that caused hangs and such are terminated.
        curs.execute(
            "select pg_terminate_backend(pid) from pg_stat_activity where datname = 'test_monster';"
        )
        curs.execute("DROP DATABASE IF EXISTS test_monster;")
        curs.execute("CREATE DATABASE test_monster;")
    connection.close()

    # Let's create the database at the right database_name:
    connection = database.connect(
        database_name="test_monster", user="postgres", password="postgres"
    )
    with connection.cursor() as curs:
        curs.execute(file_contents(f"{Path(__file__).parent.parent}/schema.sql"))
        curs.execute("ALTER ROLE monster WITH PASSWORD 'monster';")
    connection.close()

    connection = database.connect(
        database_name="test_monster", user="monster", password="monster"
    )
    yield connection

    connection.close()


def file_contents(path):
    with open(path) as f:
        return f.read()
