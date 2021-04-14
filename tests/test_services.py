import pytest

def test_verification_app_is_running(test_db, client):
    # The test_db is needed because a zero-result query is performed to see if there is data.
    rv = client.get('/')
    assert b'Lookup' in rv.data