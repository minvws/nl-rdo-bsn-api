import json
import pytest
import nacl.hash
import nacl.utils
import nacl.secret
import nacl.public
from jwkest.jws import JWS
from jwkest import jws
from jwkest.jwk import RSAKey, rsa_load
from bsn_to_name import config, database
from bsn_to_name.appfactory import create_app
from nacl.encoding import HexEncoder
from nacl.encoding import Base64Encoder

TEST_ACCESS_TOKEN = (
    "test_access_token__test_access_token__test_access_token__test_access_token"
)


def get_test_rawkey_from_file(keyfile):
    with open(keyfile, "r") as infile:
        rawkey = infile.read().strip()

    return rawkey


def decrypt_test_value(value, private_key):
    box = nacl.public.SealedBox(private_key)
    value_decrypted = box.decrypt(value, encoder=HexEncoder)
    return (
        value_decrypted.decode()
        if isinstance(value_decrypted, bytes)
        else value_decrypted
    )


def decrypt_test_secretbox_value(value, private_key):
    box = nacl.secret.SecretBox(private_key, encoder=Base64Encoder)
    nonce = Base64Encoder.decode(value["nonce"])
    value_decrypted = box.decrypt(
        value["payload"], nonce, encoder=Base64Encoder
    ).decode()
    return (
        value_decrypted.decode()
        if isinstance(value_decrypted, bytes)
        else value_decrypted
    )


def create_test_dossier_entry(
    bsn_external, first_vaccination, second_vaccination, vaccine_name, lot_number, note
):
    connection = database.connect(
        database_name="test_monster", user="postgres", password="postgres"
    )
    with connection.cursor() as cursor:
        columns = [
            "bsn_external",
            "first_vaccination",
            "second_vaccination",
            "vaccine_name",
            "lot_number",
            "note",
        ]
        values = [
            bsn_external,
            first_vaccination,
            second_vaccination,
            vaccine_name,
            lot_number,
            note,
        ]
        # fmt: off
        sql = (
                "INSERT INTO public.dossiers " # nosec test method
                "({}) VALUES ({})".format(
                    ", ".join(columns),
                    ', '.join(['%s'] * len(columns))
                )
            )
        # fmt: on
        cursor.execute(sql, values)


def encrypt_test_value(value, public_key):
    box = nacl.public.SealedBox(public_key)
    return box.encrypt(value.encode(), encoder=Base64Encoder).decode("utf-8")


def get_audit_trails():
    connection = database.connect(
        database_name="test_monster", user="postgres", password="postgres"
    )
    connection.set_session(autocommit=True)
    out = []

    test_audit_private_key = get_test_rawkey_from_file("secrets/audit_db_key.priv")
    with connection.cursor() as cursor:
        # fmt: off
        sql = (
            'SELECT user_email, request, bsn_external, created_at, failed FROM public.audit_trails'
        )
        # fmt: on
        cursor.execute(sql)
        for user_email, request, bsn_external, created_at, failed in cursor.fetchall():
            info = decrypt_test_value(
                request,
                nacl.public.PrivateKey(test_audit_private_key, encoder=Base64Encoder),
            )
            if info:
                info = json.loads(info)
            out.append(
                {
                    "user_email": user_email,
                    "request": info,
                    "bsn_external": bsn_external,
                    "created_at": created_at,
                    "failed": failed,
                }
            )

    return out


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


def test_validate_salt_length():
    with pytest.raises(SystemError, match=r".*bytes.*"):
        create_app(
            {
                "access_token": "client1-BRBA-aaaa_access_token_testing_me_with_one_or_more_token",
                "dossier_static_salt": "aaaaaaaaaaaaaaaab",
            }
        )

    with pytest.raises(SystemError, match=r".*dossier_static_salt.*"):
        create_app(
            {
                "access_token": "client1-BRBA-aaaa_access_token_testing_me_with_one_or_more_token",
                "dossier_static_salt": "",
            }
        )


def test_disable_jwt(client, test_db, caplog):
    config.config["JWT"]["ENABLED"] = "False"
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )

    json_data = response.get_json()
    data = json_data.get("data")

    assert data
    assert data.get("firstNames")
    assert data.get("prefixSurname")
    assert data.get("surname")
    assert data.get("location")
    # JWT should be disabled
    assert not data.get("jwt")
    assert not data.get("errors")

    # Data should be encrypted
    assert data.get("firstNames") != "Voornaam"
    assert data.get("surname") != "Achternaam"
    assert data.get("prefixSurname") != "Tussenvoegsel"
    assert data.get("dossiers") != []


def test_enable_jwt(client, test_db, caplog, redis_connection):
    config.config["JWT"]["ENABLED"] = "True"
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )

    json_data = response.get_json()
    data = json_data.get("data")

    assert data
    assert data.get("firstNames")
    assert data.get("prefixSurname")
    assert data.get("surname")
    assert data.get("location")
    # JWT should be enabled
    assert data.get("jwt")
    assert not data.get("errors")

    # Data should be encrypted
    assert data.get("firstNames") != "Voornaam"
    assert data.get("surname") != "Achternaam"
    assert data.get("prefixSurname") != "Tussenvoegsel"
    assert data.get("dossiers") != []


def test_validate_request(client, test_db):
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key
    # Testing if partial token fails
    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": "something",
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": "st_access_token__test_access_token__test_access_to",
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Access token missing or undefined."]}

    # This should log new audit trail to the database
    audit_trails = get_audit_trails()
    assert audit_trails
    assert audit_trails[0]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[0]["request"]
    assert audit_trails[0]["created_at"]
    assert audit_trails[0]["failed"]

    # Testing if missing or undefined token fails
    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": "something",
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": None,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Access token missing or undefined."]}

    # This should log new audit trail to the database
    audit_trails = get_audit_trails()
    assert audit_trails[1]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[1]["request"]
    assert audit_trails[1]["created_at"]
    assert audit_trails[1]["failed"]

    # Testing correct token passes
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000014", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()

    # This should log new audit trail to the database
    audit_trails = get_audit_trails()
    assert audit_trails[2]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[2]["created_at"]
    assert not audit_trails[2]["failed"]

    # Test if the audit trail contains correct information
    assert audit_trails[2]["request"] == {
        "user_email": "testgebruiker@rijksoverheid.nl",
        "user_name": "test gebruiker",
        "user_role": "05",
        "user_role_text": "registrant",
        "organisation": "12345678",
        "admin_email": "testadmin@rijksoverheid.nl",
        "admin_name": "test admin",
        "activity_code": "[oid],Monster,010001,'Inzage bsn bij SVZB'",
        "authorization": "uzi-pas/client-cert/access_token",
        "consent_profile": "Geen bijzonderheden",
        "access_control": "TTTF",
        "source": "prod/svbz",
        "relation": "onbekend",
        "bsn": "000000014",
        "date_of_birth": "01051970",
        "activity": "User attemped to request information",
    }


def test_required_fields(client, test_db, redis_connection):
    response = client.post(
        "/lookup",
        json={
            "access_token": TEST_ACCESS_TOKEN,
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Missing parameters in request"]}
    audit_trails = get_audit_trails()
    assert not audit_trails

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
    audit_trails = get_audit_trails()
    assert not audit_trails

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
    audit_trails = get_audit_trails()
    assert not audit_trails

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
    audit_trails = get_audit_trails()
    assert not audit_trails

    response = client.post(
        "/lookup",
        json={
            "bsn": "something",
            "date_of_birth": "something",
            "public_key": "something",
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()
    assert json_data == {"errors": ["Failed to decrypt data"]}


def test_no_date_of_birth_provided_but_postal_code(
    client, test_db, redis_connection, caplog
):
    config.config["DEFAULT"]["APP_MODE"] = "ZKVI"
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            # providing postal_code only
            "postal_code": encrypt_test_value("1234", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()

    data = json_data.get("data")

    assert data
    assert data.get("firstNames")
    assert data.get("prefixSurname")
    assert data.get("surname")
    assert data.get("location")
    assert data.get("jwt")
    assert not data.get("errors")

    # Data should be encrypted
    assert data.get("firstNames") != "Voornaam"
    assert data.get("surname") != "Achternaam"
    assert data.get("prefixSurname") != "Tussenvoegsel"
    assert data.get("dossiers") != []

    assert decrypt_test_value(data["firstNames"], frontend_private_key) == "Voornaam"
    assert decrypt_test_value(data["surname"], frontend_private_key) == "Achternaam"
    assert decrypt_test_value(data["dossiers"], frontend_private_key) == "[]"
    assert (
        decrypt_test_value(data["prefixSurname"], frontend_private_key)
        == "Tussenvoegsel"
    )
    assert decrypt_test_value(data["location"], frontend_private_key) == "TestLocatie"

    # Test JWT token
    assert decrypt_test_value(data["jwt"], frontend_private_key)
    decrypted_jwt_value = decrypt_test_value(data["jwt"], frontend_private_key)
    jws_object = JWS()
    signing_key = RSAKey(
        key=rsa_load("secrets/private_unencrypted.pem"), alg="RS256", kid="RSAKEYID"
    )
    decoded_jwt_token = jws_object.verify_compact(
        decrypted_jwt_value, keys=[signing_key], allow_none=True
    )
    assert decoded_jwt_token["iss"] == config.config["JWT"]["ISS"]
    assert (
        decoded_jwt_token["sub"]
        == "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe"
    )
    assert decoded_jwt_token["aud"] == [config.config["JWT"]["AUD"]]
    assert decoded_jwt_token["iat"]
    assert decoded_jwt_token["nonce"]
    assert decoded_jwt_token["exp"] == decoded_jwt_token["iat"] + int(
        config.config["JWT"]["LIFETIME"]
    )

    access_token_value = {
        "iss": config.config["JWT"]["ISS"],
        "sub": "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe",
        "aud": [config.config["JWT"]["AUD"]],
        "iat": int(decoded_jwt_token["iat"]),
        "exp": int(decoded_jwt_token["iat"]) + int(config.config["JWT"]["LIFETIME"]),
    }
    test_at_hash = jws.left_hash(
        json.dumps(access_token_value).encode("utf-8"), "HS256"
    )

    # Test if access token hash is correct
    assert decoded_jwt_token["at_hash"] == test_at_hash

    audit_trails = get_audit_trails()
    assert audit_trails[0]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[0]["request"]
    assert audit_trails[0]["created_at"]
    assert not audit_trails[0]["failed"]
    # Test if the audit trail contains correct information
    assert audit_trails[0]["request"] == {
        "user_email": "testgebruiker@rijksoverheid.nl",
        "user_name": "test gebruiker",
        "user_role": "05",
        "user_role_text": "registrant",
        "organisation": "12345678",
        "admin_email": "testadmin@rijksoverheid.nl",
        "admin_name": "test admin",
        "activity_code": "[oid],Monster,010001,'Inzage bsn bij SVZB'",
        "authorization": "uzi-pas/client-cert/access_token",
        "consent_profile": "Geen bijzonderheden",
        "access_control": "TTTF",
        "source": "prod/svbz",
        "relation": "onbekend",
        "bsn": "000000012",
        # Audit trail should contain postal code
        "postal_code": "1234",
        "activity": "User attemped to request information",
    }

    # Test if bsn was written to Redis
    redis_access_key = (
        config.config["JWT"]["REDIS_PREFIX"] + decoded_jwt_token["at_hash"]
    )
    redis_result = redis_connection.get(redis_access_key)
    assert redis_result
    redis_result_decoded = json.loads(Base64Encoder.decode(redis_result))
    decrypted_redis_bsn = decrypt_test_secretbox_value(
        redis_result_decoded, get_test_rawkey_from_file("secrets/redis_bsn_key.pub")
    )
    assert decrypted_redis_bsn == "000000012"


def test_lookup_bsn(client, test_db, caplog, redis_connection):
    config.config["DEFAULT"]["APP_MODE"] = "ZKVI"
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()

    data = json_data.get("data")

    assert data
    assert data.get("firstNames")
    assert data.get("prefixSurname")
    assert data.get("surname")
    assert data.get("location")
    assert data.get("jwt")
    assert not data.get("errors")

    # Data should be encrypted
    assert data.get("firstNames") != "Voornaam"
    assert data.get("surname") != "Achternaam"
    assert data.get("prefixSurname") != "Tussenvoegsel"
    assert data.get("dossiers") != []

    assert decrypt_test_value(data["firstNames"], frontend_private_key) == "Voornaam"
    assert decrypt_test_value(data["surname"], frontend_private_key) == "Achternaam"
    assert decrypt_test_value(data["dossiers"], frontend_private_key) == "[]"
    assert (
        decrypt_test_value(data["prefixSurname"], frontend_private_key)
        == "Tussenvoegsel"
    )
    assert decrypt_test_value(data["location"], frontend_private_key) == "TestLocatie"

    # Test JWT token
    assert decrypt_test_value(data["jwt"], frontend_private_key)
    decrypted_jwt_value = decrypt_test_value(data["jwt"], frontend_private_key)
    jws_object = JWS()
    signing_key = RSAKey(
        key=rsa_load("secrets/private_unencrypted.pem"), alg="RS256", kid="RSAKEYID"
    )
    decoded_jwt_token = jws_object.verify_compact(
        decrypted_jwt_value, keys=[signing_key], allow_none=True
    )
    assert decoded_jwt_token["iss"] == config.config["JWT"]["ISS"]
    assert (
        decoded_jwt_token["sub"]
        == "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe"
    )
    assert decoded_jwt_token["aud"] == [config.config["JWT"]["AUD"]]
    assert decoded_jwt_token["iat"]
    assert decoded_jwt_token["nonce"]
    assert decoded_jwt_token["exp"] == decoded_jwt_token["iat"] + int(
        config.config["JWT"]["LIFETIME"]
    )

    access_token_value = {
        "iss": config.config["JWT"]["ISS"],
        "sub": "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe",
        "aud": [config.config["JWT"]["AUD"]],
        "iat": int(decoded_jwt_token["iat"]),
        "exp": int(decoded_jwt_token["iat"]) + int(config.config["JWT"]["LIFETIME"]),
    }
    test_at_hash = jws.left_hash(
        json.dumps(access_token_value).encode("utf-8"), "HS256"
    )

    # Test if access token hash is correct
    assert decoded_jwt_token["at_hash"] == test_at_hash

    audit_trails = get_audit_trails()
    assert audit_trails[0]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[0]["request"]
    assert audit_trails[0]["created_at"]
    assert not audit_trails[0]["failed"]

    assert audit_trails[0]["request"] == {
        "user_email": "testgebruiker@rijksoverheid.nl",
        "user_name": "test gebruiker",
        "user_role": "05",
        "user_role_text": "registrant",
        "organisation": "12345678",
        "admin_email": "testadmin@rijksoverheid.nl",
        "admin_name": "test admin",
        "activity_code": "[oid],Monster,010001,'Inzage bsn bij SVZB'",
        "authorization": "uzi-pas/client-cert/access_token",
        "consent_profile": "Geen bijzonderheden",
        "access_control": "TTTF",
        "source": "prod/svbz",
        "relation": "onbekend",
        "bsn": "000000012",
        "date_of_birth": "01051970",
        "activity": "User attemped to request information",
    }

    # Test if bsn was written to Redis
    redis_access_key = (
        config.config["JWT"]["REDIS_PREFIX"] + decoded_jwt_token["at_hash"]
    )
    redis_result = redis_connection.get(redis_access_key)
    assert redis_result
    redis_result_decoded = json.loads(Base64Encoder.decode(redis_result))
    decrypted_redis_bsn = decrypt_test_secretbox_value(
        redis_result_decoded, get_test_rawkey_from_file("secrets/redis_bsn_key.pub")
    )
    assert decrypted_redis_bsn == "000000012"


def test_lookup_bsn_rvig(client, test_db, caplog, redis_connection):
    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    # Setting APP_MODE to something else than ZKVI
    config.config["DEFAULT"]["APP_MODE"] = "HKVI"
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )
    json_data = response.get_json()

    data = json_data.get("data")

    assert data
    assert data.get("firstNames")
    assert data.get("prefixSurname")
    assert data.get("surname")
    assert data.get("location")
    assert data.get("jwt")
    assert data.get("gender")
    assert data.get("honorary_title")
    assert data.get("postal_code")
    assert data.get("infix_partner")
    assert data.get("designation_name")
    assert data.get("surname_partner")
    assert data.get("street_name")
    assert data.get("house_number")
    assert data.get("house_letter")
    assert data.get("house_number_additional")
    assert data.get("info_house_number")
    assert data.get("location_information")
    assert data.get("country_address_foreign")
    assert data.get("first_row_foreign_address")
    assert data.get("second_row_foreign_address")
    assert data.get("third_row_foreign_address")
    assert data.get("date_of_birth")
    assert not data.get("errors")

    # Data should be encrypted
    assert data.get("firstNames") != "Voornaam"
    assert data.get("surname") != "Achternaam"
    assert data.get("prefixSurname") != "Tussenvoegsel"
    assert data.get("gender") != "V"
    assert data.get("honorary_title") != "PS"
    assert data.get("postal_code") != "1234AB"
    assert data.get("infix_partner") != "van"
    assert data.get("designation_name") != "E"
    assert data.get("surname_partner") != "Peters"
    assert data.get("street_name") != "Banenenweg"
    assert data.get("house_number") != "66"
    assert data.get("house_letter") != "A"
    assert data.get("house_number_additional") != "B"
    assert data.get("info_house_number") != "Eerste verdieping"
    assert data.get("location_information") != "Middelste gebouw"
    assert data.get("country_address_foreign") != "Duitsland"
    assert data.get("first_row_foreign_address") != "Pariser Platz"
    assert data.get("second_row_foreign_address") != "10117 Berlin"
    assert data.get("third_row_foreign_address") != "Platz"
    assert data.get("date_of_birth") != "19870401"

    assert decrypt_test_value(data["firstNames"], frontend_private_key) == "Voornaam"
    assert decrypt_test_value(data["surname"], frontend_private_key) == "Achternaam"
    assert decrypt_test_value(data["gender"], frontend_private_key) == "V"
    assert decrypt_test_value(data["honorary_title"], frontend_private_key) == "PS"

    assert decrypt_test_value(data["postal_code"], frontend_private_key) == "1234AB"
    assert decrypt_test_value(data["infix_partner"], frontend_private_key) == "van"
    assert decrypt_test_value(data["designation_name"], frontend_private_key) == "E"
    assert decrypt_test_value(data["surname_partner"], frontend_private_key) == "Peters"
    assert decrypt_test_value(data["street_name"], frontend_private_key) == "Banenenweg"
    assert decrypt_test_value(data["house_number"], frontend_private_key) == "66"
    assert decrypt_test_value(data["house_letter"], frontend_private_key) == "A"
    assert (
        decrypt_test_value(data["house_number_additional"], frontend_private_key) == "B"
    )
    assert (
        decrypt_test_value(data["info_house_number"], frontend_private_key)
        == "Eerste verdieping"
    )
    assert (
        decrypt_test_value(data["location_information"], frontend_private_key)
        == "Middelste gebouw"
    )
    assert (
        decrypt_test_value(data["country_address_foreign"], frontend_private_key)
        == "Duitsland"
    )
    assert (
        decrypt_test_value(data["first_row_foreign_address"], frontend_private_key)
        == "Pariser Platz"
    )
    assert (
        decrypt_test_value(data["second_row_foreign_address"], frontend_private_key)
        == "10117 Berlin"
    )
    assert (
        decrypt_test_value(data["third_row_foreign_address"], frontend_private_key)
        == "Platz"
    )
    assert decrypt_test_value(data["date_of_birth"], frontend_private_key) == "19870401"

    assert (
        decrypt_test_value(data["prefixSurname"], frontend_private_key)
        == "Tussenvoegsel"
    )
    assert decrypt_test_value(data["location"], frontend_private_key) == "TestLocatie"

    # Test JWT token
    assert decrypt_test_value(data["jwt"], frontend_private_key)
    decrypted_jwt_value = decrypt_test_value(data["jwt"], frontend_private_key)
    jws_object = JWS()
    signing_key = RSAKey(
        key=rsa_load("secrets/private_unencrypted.pem"), alg="RS256", kid="RSAKEYID"
    )
    decoded_jwt_token = jws_object.verify_compact(
        decrypted_jwt_value, keys=[signing_key], allow_none=True
    )
    assert decoded_jwt_token["iss"] == config.config["JWT"]["ISS"]
    assert (
        decoded_jwt_token["sub"]
        == "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe"
    )
    assert decoded_jwt_token["aud"] == [config.config["JWT"]["AUD"]]
    assert decoded_jwt_token["iat"]
    assert decoded_jwt_token["nonce"]
    assert decoded_jwt_token["exp"] == decoded_jwt_token["iat"] + int(
        config.config["JWT"]["LIFETIME"]
    )

    access_token_value = {
        "iss": config.config["JWT"]["ISS"],
        "sub": "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe",
        "aud": [config.config["JWT"]["AUD"]],
        "iat": int(decoded_jwt_token["iat"]),
        "exp": int(decoded_jwt_token["iat"]) + int(config.config["JWT"]["LIFETIME"]),
    }
    test_at_hash = jws.left_hash(
        json.dumps(access_token_value).encode("utf-8"), "HS256"
    )

    # Test if access token hash is correct
    assert decoded_jwt_token["at_hash"] == test_at_hash

    audit_trails = get_audit_trails()
    assert audit_trails[0]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[0]["request"]
    assert audit_trails[0]["created_at"]
    assert not audit_trails[0]["failed"]

    assert audit_trails[0]["request"] == {
        "user_email": "testgebruiker@rijksoverheid.nl",
        "user_name": "test gebruiker",
        "user_role": "05",
        "user_role_text": "registrant",
        "organisation": "12345678",
        "admin_email": "testadmin@rijksoverheid.nl",
        "admin_name": "test admin",
        "activity_code": "[oid],Monster,010001,'Inzage bsn bij SVZB'",
        "authorization": "uzi-pas/client-cert/access_token",
        "consent_profile": "Geen bijzonderheden",
        "access_control": "TTTF",
        "source": "prod/svbz",
        "relation": "onbekend",
        "bsn": "000000012",
        "date_of_birth": "01051970",
        "activity": "User attemped to request information",
    }

    # Test if bsn was written to Redis
    redis_access_key = (
        config.config["JWT"]["REDIS_PREFIX"] + decoded_jwt_token["at_hash"]
    )
    redis_result = redis_connection.get(redis_access_key)
    assert redis_result
    redis_result_decoded = json.loads(Base64Encoder.decode(redis_result))
    decrypted_redis_bsn = decrypt_test_secretbox_value(
        redis_result_decoded, get_test_rawkey_from_file("secrets/redis_bsn_key.pub")
    )
    assert decrypted_redis_bsn == "000000012"


def test_lookup_bsn_with_dossier_data(client, test_db, test_config, redis_connection):
    # Make a hash
    config.config["DEFAULT"]["APP_MODE"] = "ZKVI"
    initial_hash = "00000001201051970Achternaam"
    bsn_external = nacl.hash.blake2b(
        initial_hash.encode(),
        salt=test_config["DOSSIER_STATIC_SALT"].encode(),
        encoder=Base64Encoder,
    ).decode()

    dossiers_private_key = get_test_rawkey_from_file("secrets/dossier_db_key.priv")
    dossiers_private_key = nacl.public.PrivateKey(
        dossiers_private_key, encoder=Base64Encoder
    )
    dossiers_public_key = dossiers_private_key.public_key

    # Make an existing test dossier
    create_test_dossier_entry(
        bsn_external,
        "2021-04-26",
        None,
        "COVID-19 VACCIN PFIZER INJVLST 0,3ML",
        "EJ6795",
        encrypt_test_value("This is a test note", dossiers_public_key),
    )

    private_key = get_test_rawkey_from_file("secrets/zkvi.priv")
    private_key = nacl.public.PrivateKey(private_key, encoder=Base64Encoder)
    public_key = private_key.public_key

    frontend_private_key = nacl.public.PrivateKey.generate()
    frontend_public_key = frontend_private_key.public_key

    response = client.post(
        "/lookup",
        json={
            "bsn": encrypt_test_value("000000012", public_key),
            "date_of_birth": encrypt_test_value("01051970", public_key),
            "public_key": bytes(frontend_public_key).hex(),
            "user_email": "testgebruiker@rijksoverheid.nl",
            "user_name": "test gebruiker",
            "access_token": TEST_ACCESS_TOKEN,
            "user_role": "registrant",
            "organisation": "12345678",
            "admin_email": "testadmin@rijksoverheid.nl",
            "admin_name": "test admin",
        },
    )

    json_data = response.get_json()
    data = json_data.get("data")

    assert data
    assert data.get("firstNames")
    assert data.get("prefixSurname")
    assert data.get("surname")
    assert data.get("location")
    assert not data.get("errors")

    # Data should be encrypted
    assert data.get("firstNames") != "Voornaam"
    assert data.get("surname") != "Achternaam"
    assert data.get("prefixSurname") != "Tussenvoegsel"
    assert data.get("dossiers") != str(
        [
            {
                "lot_number": "EJ6795",
                "vaccine_name": "COVID-19 VACCIN PFIZER INJVLST 0,3ML",
                "first_vaccination": "2021-04-26",
                "second_vaccination": None,
                "note": "This is a test key",
            }
        ]
    )

    assert decrypt_test_value(data["firstNames"], frontend_private_key) == "Voornaam"
    assert decrypt_test_value(data["surname"], frontend_private_key) == "Achternaam"
    assert (
        decrypt_test_value(data["prefixSurname"], frontend_private_key)
        == "Tussenvoegsel"
    )
    assert decrypt_test_value(data["location"], frontend_private_key) == "TestLocatie"
    assert decrypt_test_value(data["jwt"], frontend_private_key)
    assert decrypt_test_value(data["dossiers"], frontend_private_key) == json.dumps(
        [
            {
                "lot_number": "EJ6795",
                "vaccine_name": "COVID-19 VACCIN PFIZER INJVLST 0,3ML",
                "first_vaccination": "2021-04-26",
                "second_vaccination": None,
                "note": "This is a test note",
            }
        ]
    )

    audit_trails = get_audit_trails()
    assert audit_trails[1]["user_email"] == "testgebruiker@rijksoverheid.nl"
    assert audit_trails[1]["request"]
    assert audit_trails[1]["created_at"]
    assert not audit_trails[1]["failed"]

    # Test JWT token
    assert decrypt_test_value(data["jwt"], frontend_private_key)
    decrypted_jwt_value = decrypt_test_value(data["jwt"], frontend_private_key)
    jws_object = JWS()
    signing_key = RSAKey(
        key=rsa_load("secrets/private_unencrypted.pem"), alg="RS256", kid="RSAKEYID"
    )
    decoded_jwt_token = jws_object.verify_compact(
        decrypted_jwt_value, keys=[signing_key], allow_none=True
    )
    assert decoded_jwt_token["iss"] == config.config["JWT"]["ISS"]
    assert (
        decoded_jwt_token["sub"]
        == "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe"
    )
    assert decoded_jwt_token["aud"] == [config.config["JWT"]["AUD"]]
    assert decoded_jwt_token["iat"]
    assert decoded_jwt_token["nonce"]
    assert decoded_jwt_token["exp"] == decoded_jwt_token["iat"] + int(
        config.config["JWT"]["LIFETIME"]
    )

    access_token_value = {
        "iss": config.config["JWT"]["ISS"],
        "sub": "eaa3c96e855089bf509db45e2405af04534aa63f118b6323dd7f1c40f203e7fe",
        "aud": [config.config["JWT"]["AUD"]],
        "iat": int(decoded_jwt_token["iat"]),
        "exp": int(decoded_jwt_token["iat"]) + int(config.config["JWT"]["LIFETIME"]),
    }
    test_at_hash = jws.left_hash(
        json.dumps(access_token_value).encode("utf-8"), "HS256"
    )

    # Test if access token hash is correct
    assert decoded_jwt_token["at_hash"] == test_at_hash

    # Test if bsn was written to Redis
    redis_access_key = (
        config.config["JWT"]["REDIS_PREFIX"] + decoded_jwt_token["at_hash"]
    )
    redis_result = redis_connection.get(redis_access_key)
    assert redis_result
    redis_result_decoded = json.loads(Base64Encoder.decode(redis_result))
    decrypted_redis_bsn = decrypt_test_secretbox_value(
        redis_result_decoded, get_test_rawkey_from_file("secrets/redis_bsn_key.pub")
    )
    assert decrypted_redis_bsn == "000000012"
