from bsn_to_name.constants import TESTS_DIR
from pathlib import Path
from bsn_to_name.bsn.models import Resultaat
import pytest
from bsn_to_name.appfactory import create_app
from bsn_to_name import database
from bsn_to_name import config
from testcontainers.redis import RedisContainer


@pytest.fixture
def fake_sbvz_data():
    return {
        "Geboortedatum": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="19700102"
        ),
        "Woonplaatsnaam": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="Den Haag"
        ),
        "Voornamen": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="Test-first-name"
        ),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="Test-prefix-surname"
        ),
        "Geslachtsnaam": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="Test-surname"
        ),
        "Postcode": Resultaat(Afwijkend=None, Opgegeven=None, Werkelijk="1234AB"),
    }


@pytest.fixture
def fake_rvig_data():
    return {
        # Categorie 01    Persoon
        "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Naomi"),
        "AanduidingNaamgebruik": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="E"
        ),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="van het"
        ),
        "Geslachtsaanduiding": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="V"),
        "Geslachtsnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Goede"),
        "AdelijkeTitel": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="PS"),
        "Geboortedatum": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="19870401"
        ),
        # Categorie 05    Huwelijk/geregistreerd partnerschap
        "GeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Peters"
        ),
        "VoorvoegselGeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="van"
        ),
        # Categorie 08    Verblijfplaats
        "Straatnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Banenenweg"),
        "Huisnummer": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="66"),
        "Huisletter": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="A"),
        "Huisnummertoevoeging": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="B"
        ),
        "AanduidingBijHuisnummer": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Eerste verdieping"
        ),
        "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="1234AB"),
        "Woonplaatsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Amsterdam"
        ),
        "Locatiebeschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Middelste gebouw"
        ),
        "LandAdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Duitsland"
        ),
        "Regel1AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Pariser Platz"
        ),
        "Regel2AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="10117 Berlin"
        ),
        "Regel3AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Platz"
        ),
    }


@pytest.fixture
def current_path():
    yield TESTS_DIR


@pytest.fixture
def test_config():
    # Creates a config that looks like a normal user.

    return {
        "USE_FAKE_SBVZ_DATA": True,
        "BSN_LOOKUP_KEY": "secrets/zkvi.priv",
        "DB_NAME": "test_monster",
        "DOSSIER_STATIC_SALT": "aaaaaaaaaaaaaaaa",
    }


@pytest.fixture
def client(test_config):
    app = create_app(
        {
            "access_token": "test_access_token__test_access_token__test_access_token__test_access_token",
            "use_fake_sbvz_data": test_config["USE_FAKE_SBVZ_DATA"],
            "bsn_lookup_key": test_config["BSN_LOOKUP_KEY"],
            "db_name": test_config["DB_NAME"],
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


@pytest.fixture
def redis_db_container(test_config):
    redis_container = RedisContainer()
    redis_container.start()
    config.config["REDIS"]["HOST"] = redis_container.get_container_host_ip()
    config.config["REDIS"]["PORT"] = redis_container.get_exposed_port(
        redis_container.port_to_expose
    )
    print("Running redis service")
    yield redis_container
    redis_container.stop()


@pytest.fixture
def redis_connection(redis_db_container):
    connection = database.redis_connect()

    yield connection
    connection.close()
