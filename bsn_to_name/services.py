import os
import json
import time
from typing import Tuple, Dict, Any
import uuid
import pickle
import secrets
import base64
import nacl.hash
import nacl.utils
import nacl.secret
import nacl.public
from nacl.secret import SecretBox
from nacl.encoding import Base64Encoder
from nacl.encoding import HexEncoder
from jwkest.jwk import RSAKey, rsa_load
from jwkest import jws
from jwkest.jws import JWS
from bsn_to_name.config import config
from bsn_to_name.rvig import rvig
from bsn_to_name import database
from bsn_to_name.bsn import BSNOpvragenService
from bsn_to_name import exceptions
from bsn_to_name import fake_data


def request_name_from_bsn(
    bsn: str, date_of_birth: str, postal_code: str, use_fake_data: bool
) -> dict:
    if use_fake_data:
        return validate_bsn_result(fake_data.FAKE_DATA, date_of_birth, postal_code)

    bsn_result = None
    if config["DEFAULT"]["BSN_SERVICE"].upper() == "SBVZ":
        try:
            bsn_service = BSNOpvragenService()
            bsn_result = bsn_service.request(bsn)
        except exceptions.ConnectionErrorException as error:
            # Unable to communicate with the BSN api
            raise Exception("BSN: Failed to retrieve persoon data from BSN.") from error
        except exceptions.BsnNotFoundException as error:
            raise exceptions.BsnNotFoundException(
                "BSN: Person not found or received other error messages"
            ) from error
    elif config["DEFAULT"]["BSN_SERVICE"].upper() == "RVIG":
        try:
            bsn_result = rvig.get_pii_from_rvig(bsn)
        except exceptions.ConnectionErrorException as error:
            # Unable to communicate with the BSN api
            raise Exception("BSN: Failed to retrieve persoon data from BSN.") from error
        except exceptions.BsnNotFoundException as error:
            raise exceptions.BsnNotFoundException(
                "BSN: Person not found or received other error messages"
            ) from error
    else:
        raise Exception("Unsupported BSN Service configured")

    # Double check for not found exception
    if (
        not bsn_result
        or (not bsn_result["Voornamen"] and not bsn_result["Geslachtsnaam"])
        or (
            not bsn_result["Voornamen"].Werkelijk
            and not bsn_result["Geslachtsnaam"].Werkelijk
        )
    ):
        raise exceptions.BsnNotFoundException(
            "BSN: Person not found or received other error messages"
        )

    return validate_bsn_result(bsn_result, date_of_birth, postal_code)


def get_bsn_result_item(bsn_result, key):
    if key in bsn_result and bsn_result[key]:
        return bsn_result[key].Werkelijk

    return ""


def validate_bsn_result(bsn_result, date_of_birth, postal_code):
    bsn_result_date = bsn_result["Geboortedatum"].Werkelijk
    bsn_result_postal_code = bsn_result["Postcode"].Werkelijk
    allow_year_in_config = "ALLOW_YEAR_FORMAT" in config["DEFAULT"]
    if date_of_birth:
        # Check by date_of_birth
        date_of_birth = date_of_birth.replace("-", "")
        allow_year_format = (
            allow_year_in_config
            and config["DEFAULT"]["ALLOW_YEAR_FORMAT"].lower() == "true"
        )
        if allow_year_format and len(date_of_birth) == 4:
            if bsn_result_date[0:4] != date_of_birth:
                raise exceptions.BsnNoMatchWithBirthDate(
                    "BSN: Failed because date of birth not identical."
                )
        elif bsn_result_date != date_of_birth:
            raise exceptions.BsnNoMatchWithBirthDate(
                "BSN: Failed because date of birth not identical."
            )
    else:
        # Check by postal_code
        if len(postal_code) == 4:
            # Only check for the digits of the postal code when provided.
            # 0000 - 9999
            bsn_result_postal_code = bsn_result_postal_code[0:4]

        if bsn_result_postal_code != postal_code:
            raise exceptions.BsnNoMatchWithPostalCode(
                "BSN: Failed because postal code not identical."
            )

    fields = {
        "firstNames": "Voornamen",
        "surname": "Geslachtsnaam",
        "prefixSurname": "VoorvoegselGeslachtsnaam",
        "gender": "Geslachtsaanduiding",
        "honorary_title": "AdelijkeTitel",
        "postal_code": "Postcode",
        "infix_partner": "VoorvoegselGeslachtsnaamPartner",
        "designation_name": "AanduidingNaamgebruik",
        "surname_partner": "GeslachtsnaamPartner",
        "street_name": "Straatnaam",
        "house_number": "Huisnummer",
        "house_letter": "Huisletter",
        "house_number_additional": "Huisnummertoevoeging",
        "info_house_number": "AanduidingBijHuisnummer",
        "location_information": "Locatiebeschrijving",
        "country_address_foreign": "LandAdresBuitenland",
        "first_row_foreign_address": "Regel1AdresBuitenland",
        "second_row_foreign_address": "Regel2AdresBuitenland",
        "third_row_foreign_address": "Regel3AdresBuitenland",
        "date_of_birth": "Geboortedatum",
    }

    location = get_bsn_result_item(bsn_result, "Woonplaatsnaam")
    if not location:
        location = get_bsn_result_item(bsn_result, "GemeenteVanInschrijving")

    out_data = {"location": location}
    for field in fields:
        if fields[field] not in bsn_result:
            continue

        out_data[field] = get_bsn_result_item(bsn_result, fields[field])

    return out_data


def create_bsn_external(bsn: str, second_hash_element: str, surname: str):
    # Retrieve the key to decrypt the results from the DB
    # Create hash for dossier
    # Second hash element could be date_of_birth if provided or postal_code
    initial_hash = bsn + second_hash_element + surname
    return nacl.hash.blake2b(
        initial_hash.encode(),
        salt=config["DEFAULT"]["DOSSIER_STATIC_SALT"].encode(),
        encoder=Base64Encoder,
    ).decode()


def request_dossiers_from_bsn(bsn_external: str) -> Tuple[dict, str]:

    out = []
    # Connect to database
    with database.connect().cursor() as cursor:
        # fmt: off
        sql = (
            'SELECT bsn_external, lot_number, vaccine_name, ' #nosec
            'first_vaccination, second_vaccination, note '
            'FROM public.dossiers '
            f"WHERE bsn_external='{bsn_external}' "
        )
        # fmt: on
        cursor.execute(sql)

        # Fetch the results from the DB
        for dossier in cursor.fetchall():
            lot_number = dossier[1]
            vaccine_name = dossier[2]
            first_vaccination = dossier[3]
            second_vaccination = dossier[4]
            note = dossier[5]

            # Decrypt note
            if note:
                note = decrypt_value(note, "DOSSIER_DB_KEY")

            if second_vaccination:
                second_vaccination = str(second_vaccination)

            out.append(
                {
                    "lot_number": lot_number,
                    "vaccine_name": vaccine_name,
                    "first_vaccination": str(first_vaccination),
                    "second_vaccination": second_vaccination,
                    "note": note,
                }
            )

    return out


def encrypt_bsn_for_jwt_token(data: Dict[str, Any]) -> bytes:
    plaintext = base64.b64encode(json.dumps(data).encode())
    nonce = nacl.utils.random(SecretBox.NONCE_SIZE)

    secret_box = SecretBox(bytes.fromhex(config["REDIS"]["REDIS_BSN_SYMM_KEY"]))
    encrypted_msg = secret_box.encrypt(plaintext, nonce=nonce)

    payload = {
        "payload": Base64Encoder.encode(encrypted_msg.ciphertext).decode(),
        "nonce": Base64Encoder.encode(encrypted_msg.nonce).decode(),
    }
    return base64.b64encode(json.dumps(payload).encode())


def generate_jwt_token_from_bsn(bsn: str):
    id_token_lifetime = int(config["JWT"]["LIFETIME"])

    # Create access token
    access_token_value = {
        "iss": config["JWT"]["ISS"],
        "sub": os.getenv("UNIT_TEST_JWT_SUB") or str(uuid.uuid4()),
        "aud": [config["JWT"]["AUD"]],
        "iat": int(time.time()),
        "exp": int(time.time()) + id_token_lifetime,
    }
    # Generate access token hash
    at_hash = jws.left_hash(json.dumps(access_token_value).encode("utf-8"), "HS256")

    # Encrypt BSN using secretBox
    encrypted_bsn = encrypt_bsn_for_jwt_token(
        {"bsn": bsn, "authorization_by_proxy": False}
    )

    encrypted_bsn = {
        "type": "recrypted",
        "result": {"bsn": encrypted_bsn},
    }

    redis_access_key = config["JWT"]["REDIS_PREFIX"] + at_hash

    # Store access_key and BSN in Redis database
    redis_connection = database.redis_connect()
    redis_connection.set(
        redis_access_key, pickle.dumps(encrypted_bsn), id_token_lifetime
    )

    # Create JWT token
    access_token_value["at_hash"] = at_hash
    access_token_value["nonce"] = secrets.token_urlsafe()
    jws_object = JWS(json.dumps(access_token_value), alg="RS256")

    # Sign JWT token using RSA key
    signing_key = RSAKey(
        key=rsa_load(config["JWT"]["RSA_SIGNING_KEY"]), alg="RS256", kid="RSAKEYID"
    )
    return jws_object.sign_compact([signing_key])


def rawkey_from_file(filename_ini_value: str = "BSN_LOOKUP_KEY"):
    keyfile = config["DEFAULT"][filename_ini_value]
    with open(keyfile, "r") as infile:  # pylint: disable=unspecified-encoding
        rawkey = infile.read().strip()

    return rawkey


def decrypt_value(value, key_name="BSN_LOOKUP_KEY"):
    key = rawkey_from_file(key_name)
    key = nacl.public.PrivateKey(key, encoder=Base64Encoder)
    box = nacl.public.SealedBox(key)
    value_decrypted = box.decrypt(value, encoder=Base64Encoder)
    return (
        value_decrypted.decode()
        if isinstance(value_decrypted, bytes)
        else value_decrypted
    )


def decrypt_request(data):
    out = {}
    for field in data:
        if not data.get(field):
            continue
        out[field] = decrypt_value(data.get(field))

    return out


def encrypt_value(value, public_key, encoding=HexEncoder):
    if not value:
        value = ""
    box = nacl.public.SealedBox(nacl.public.PublicKey(public_key, encoder=encoding))
    return box.encrypt(value.encode(), encoder=HexEncoder).decode("utf-8")


def encrypt_request(data, public_key):
    encrypted_data = {
        "firstNames": encrypt_value(data["firstNames"], public_key),
        "surname": encrypt_value(data["surname"], public_key),
        "prefixSurname": encrypt_value(data["prefixSurname"], public_key),
        "location": encrypt_value(data["location"], public_key),
    }

    if "dossiers" in data:
        encrypted_data["dossiers"] = encrypt_value(
            json.dumps(data["dossiers"]), public_key
        )

    for field in [
        "gender",
        "honorary_title",
        "postal_code",
        "infix_partner",
        "designation_name",
        "surname_partner",
        "street_name",
        "house_number",
        "house_letter",
        "house_number_additional",
        "info_house_number",
        "location_information",
        "country_address_foreign",
        "first_row_foreign_address",
        "second_row_foreign_address",
        "second_row_foreign_address",
        "third_row_foreign_address",
        "date_of_birth",
        "bsn_external",
    ]:
        if field in data:
            encrypted_data[field] = encrypt_value(data[field], public_key)

    # Adding JWT unencrypted
    if "jwt" in data:
        encrypted_data["jwt"] = data["jwt"]

    return encrypted_data


def create_audit_trail(
    event, request_data, action_code, is_authenticated=False, bsn_external=None
):
    user_email = request_data.get("user_email")
    request_data["activity"] = event
    failed = False
    if not is_authenticated:
        request_data["authorization"] = "UNAUTHORIZED"
        failed = True

    key = rawkey_from_file("audit_db_key")
    request_data = json.dumps(request_data)
    request_data = encrypt_value(request_data, key, Base64Encoder)
    with database.connect().cursor() as cursor:
        columns = [
            "user_email",
            "request",
            "bsn_external",
            "event_code",
            "action_code",
            "allowed_admin_view",
            "failed",
        ]
        values = [
            user_email,
            request_data,
            bsn_external,
            "010001",
            action_code,
            True,
            failed,
        ]

        column_string = ", ".join(columns)
        values_string = ", ".join(["%s"] * len(columns))
        # fmt: off
        sql = (
                "INSERT INTO public.audit_trails " # nosec
                f"({column_string}) VALUES ({values_string})"
            )
        # fmt: on
        cursor.execute(sql, values)
