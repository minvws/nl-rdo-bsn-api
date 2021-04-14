import pytest
from bsn_to_name.appfactory import create_app

@pytest.fixture
def client(test_config):
    app = create_app(
        {
            # 'db_name': 'test_bsn_to_name',
            'sbvz_cert': test_config["sbvz_cert"],
            'sbvz_wsdl_environment': test_config["sbvz_wsdl_environment"],
            'access_tokens': ['test_access_token__test_access_token__test_access_token__test_access_token'],
            "secrets_store": test_config["secrets_store"],
        }
    )
    with app.test_client() as client:
        yield client
