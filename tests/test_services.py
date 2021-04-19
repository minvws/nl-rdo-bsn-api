import pytest
from bsn_to_name.appfactory import create_app

TEST_ACCESS_TOKEN = (
    "test_access_token__test_access_token__test_access_token__test_access_token"
)


def test_verification_app_is_running(client):
    # The test_db is needed because a zero-result query is performed to see if there is data.
    rv = client.get("/")
    assert b"Lookup" in rv.data


def test_validate_configured_access_token():
    # No access tokens means crash:
    with pytest.raises(SystemError, match=r".*empty.*"):
        create_app({"access_token": ""})

    # Too short access token defined.
    with pytest.raises(SystemError, match=r".*is too short*"):
        create_app({"access_token": "secret"})

    with pytest.raises(SystemError, match=r".*is too long*"):
        create_app(
            {
                "access_token": "01234567890123456789012345678901234"
                "567890123456789012345678901234567890123456789"
                "01234567890123456789012345678901234567890123456789012345678901234567890123456789"
                "01234567890123456789012345678901234567890123456789012345678901234567890123456789"
                "01234567890123456"
            }
        )

    with pytest.raises(ValueError, match=r".*example tokens.*"):
        create_app(
            {
                "access_token": "client1-BRBA-demo_access_token_replace_me_with_one_or_more_token",
            }
        )


def test_validate_request(client):
    # Testing if partial token fails
    response = client.post(
        "/lookup",
        json={
            "access_token": "st_access_token__test_access_token__test_access_to",
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Access token missing or undefined."]}

    # Testing if missing or undefined token fails
    response = client.post(
        "/lookup",
        json={
            "access_token": None,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Access token missing or undefined."]}

    # Testing correct token passes
    response = client.post(
        "/lookup",
        json={
            "access_token": TEST_ACCESS_TOKEN,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Missing parameters in request"]}


def test_required_fields(client):
    response = client.post(
        "/lookup",
        json={
            "access_token": TEST_ACCESS_TOKEN,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Missing parameters in request"]}

    response = client.post(
        "/lookup",
        json={
            "bsn": "something",
            "date_of_birth": "something",
            "access_token": TEST_ACCESS_TOKEN,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Missing parameters in request"]}

    response = client.post(
        "/lookup",
        json={
            "bsn": "something",
            "public_key": "something",
            "access_token": TEST_ACCESS_TOKEN,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Missing parameters in request"]}

    response = client.post(
        "/lookup",
        json={
            "bsn": "something",
            "date_of_birth": "something",
            "public_key": "something",
            "access_token": TEST_ACCESS_TOKEN,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Failed to decrypt data"]}
