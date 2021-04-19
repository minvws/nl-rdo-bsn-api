import pytest
from bsn_to_name.appfactory import create_app


@pytest.fixture
def test_config():
    # Creates a config that looks like a normal user.

    return {"use_fake_svbz_data": True, "bsn_lookup_key": "secrets/zkvi.priv"}


@pytest.fixture
def client(test_config):
    app = create_app(
        {
            "access_token": "test_access_token__test_access_token__test_access_token__test_access_token",
            "use_fake_svbz_data": test_config["use_fake_svbz_data"],
            "bsn_lookup_key": test_config["bsn_lookup_key"],
        }
    )
    with app.test_client() as client:
        yield client
