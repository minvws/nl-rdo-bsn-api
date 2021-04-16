import json
import nacl.hash
import nacl.utils
import nacl.secret
import nacl.public
import base64
from bsn_to_name.config import config
from nacl.encoding import HexEncoder
from nacl.encoding import Base64Encoder
from bsn_to_name.bsn import BSNOpvragenService
from bsn_to_name.hsm import RetrieveHSMKey

FAKE_RESULT = {
    'firstNames': 'Test_name',
    'surname': 'Test_surname',
    'prefixSurname': 'Test_prefix_surname',
    'location': 'Amsterdam'
}

def request_name_from_bsn(bsn: str, date_of_birth: str, use_fake_data: bool) -> dict:
    if use_fake_data:
        return FAKE_RESULT

    try:
        _BSN_SERVICE = BSNOpvragenService()
        bsn_result = _BSN_SERVICE.request(bsn)
    except ValueError as error:
        raise Exception('BSN: Failed to retrieve persoon data from BSN.') from error

    date_of_birth = date_of_birth.replace("-", "")
    if bsn_result['Geboortedatum'].Werkelijk != date_of_birth:
        raise Exception('BSN: Failed because date of birth not identical.')

    return {
        'firstNames': bsn_result.get('Voornamen', {}).get("Werkelijk"),
        'surname': bsn_result.get('Geslachtsnaam', {}).get("Werkelijk"),
        'prefixSurname': bsn_result.get('VoorvoegselGeslachtsnaam', {}).get("Werkelijk"),
        'location': bsn_result.get('Woonplaatsnaam', {}).get("Werkelijk")
        }

def decrypt_value(value):
    keyid, key = RetrieveHSMKey().retrieve_rawkey(filename='bsn_lookup_key')
    key = nacl.public.PrivateKey(key, encoder=Base64Encoder)
    box = nacl.public.SealedBox(key)
    value_decrypted = box.decrypt(value, encoder=Base64Encoder)
    return value_decrypted.decode() \
        if isinstance(value_decrypted, bytes) \
        else value_decrypted

def decrypt_request(data):
    out = {}
    for field in data:
        out[field] = decrypt_value(data.get(field))

    return out

def encrypt_value(value, public_key):
    if not value: 
        value = ""
    box = nacl.public.SealedBox(
        nacl.public.PublicKey(public_key, encoder=HexEncoder)
    )
    return box.encrypt(value.encode(), encoder=HexEncoder).decode("utf-8")

def encrypt_request(data, public_key):
    return {
        'firstNames': encrypt_value(data["firstNames"], public_key),
        'surname': encrypt_value(data["surname"], public_key),
        'prefixSurname': encrypt_value(data["prefixSurname"], public_key),
        'location': encrypt_value(data["location"], public_key),
    }
