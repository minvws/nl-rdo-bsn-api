import json
from typing import Tuple
import nacl.hash
import nacl.utils
import nacl.secret
import nacl.public
from nacl.encoding import Base64Encoder
from nacl.encoding import HexEncoder
from bsn_to_name import database
from bsn_to_name.bsn import (
    BSNOpvragenService,
    ConnectionErrorException,
    ErrorMessageException,
)

from bsn_to_name.config import config

FAKE_RESULT = {
    "firstNames": "Voornaam",
    "surname": "Achternaam",
    "prefixSurname": "Tussenvoegsel",
    "location": "TestLocatie",
}


class BsnNotFoundException(Exception):
    pass


class BsnNoMatchWithBirthDate(Exception):
    pass


def request_name_from_bsn(bsn: str, date_of_birth: str, use_fake_data: bool) -> dict:
    if use_fake_data:
        return FAKE_RESULT

    try:
        bsn_service = BSNOpvragenService()
        bsn_result = bsn_service.request(bsn)
    except ErrorMessageException as error:
        # The BSN api returned error messages
        raise BsnNotFoundException(
            "BSN: Person not found or received other error messages"
        ) from error
    except ConnectionErrorException as error:
        # Unable to communicate with the BSN api
        raise Exception("BSN: Failed to retrieve persoon data from BSN.") from error

    # Double check for not found exception
    if not bsn_result["Voornamen"] or not bsn_result["Voornamen"].Werkelijk:
        raise BsnNotFoundException(
            "BSN: Person not found or received other error messages"
        )

    date_of_birth = date_of_birth.replace("-", "")
    if bsn_result["Geboortedatum"].Werkelijk != date_of_birth:
        raise BsnNoMatchWithBirthDate(
            "BSN: Failed because date of birth not identical."
        )

    location = bsn_result["Woonplaatsnaam"].Werkelijk
    if not location:
        location = bsn_result["GemeenteVanInschrijving"].Werkelijk

    return {
        "firstNames": bsn_result["Voornamen"].Werkelijk,
        "surname": bsn_result["Geslachtsnaam"].Werkelijk,
        "prefixSurname": bsn_result["VoorvoegselGeslachtsnaam"].Werkelijk,
        "location": location,
    }


def request_dossiers_from_bsn(
    bsn: str, date_of_birth: str, surname: str
) -> Tuple[dict, str]:
    # Retrieve the key to decrypt the results from the DB
    # Create hash for dossier
    initial_hash = bsn + date_of_birth + surname
    bsn_external = nacl.hash.blake2b(
        initial_hash.encode(),
        salt=config["DEFAULT"]["DOSSIER_STATIC_SALT"].encode(),
        encoder=Base64Encoder,
    ).decode()

    out = []

    # Connect to database
    with database.connect().cursor() as cursor:
        # fmt: off
        sql = (
            'SELECT bsn_external, lot_number, vaccine_name, ' #nosec
            'first_vaccination, second_vaccination, note '
            'FROM public.dossiers '
            "WHERE bsn_external='{0}' ".format(bsn_external)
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

    return out, bsn_external


def rawkey_from_file(filename_ini_value: str = "BSN_LOOKUP_KEY"):
    keyfile = config["DEFAULT"][filename_ini_value]
    with open(keyfile, "r") as infile:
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
        out[field] = decrypt_value(data.get(field))

    return out


def encrypt_value(value, public_key, encoding=HexEncoder):
    if not value:
        value = ""
    box = nacl.public.SealedBox(nacl.public.PublicKey(public_key, encoder=encoding))
    return box.encrypt(value.encode(), encoder=HexEncoder).decode("utf-8")


def encrypt_request(data, public_key):
    return {
        "firstNames": encrypt_value(data["firstNames"], public_key),
        "surname": encrypt_value(data["surname"], public_key),
        "prefixSurname": encrypt_value(data["prefixSurname"], public_key),
        "location": encrypt_value(data["location"], public_key),
        "dossiers": encrypt_value(json.dumps(data["dossiers"]), public_key),
    }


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

        # fmt: off
        sql = (
                "INSERT INTO public.audit_trails " # nosec test method
                "({}) VALUES ({})".format(
                    ", ".join(columns),
                    ', '.join(['%s'] * len(columns))
                )
            )
        # fmt: on
        cursor.execute(sql, values)
