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
    'firstNames': {
        'Werkelijk': 'Test_name'
    },
    'surname': {
        'Werkelijk': 'Test_surname'
    },
    'prefixSurname': {
        'Werkelijk': 'Test_prefix_surname'
    }
}

def request_name_from_bsn(bsn: str, year_of_birth: str) -> dict:
    if config["DEFAULT"]["use_fake_svbz_data"]:
        return FAKE_RESULT

    _BSN_SERVICE = BSNOpvragenService()
    try:
        bsn_result = _BSN_SERVICE.request(bsn)
    except ValueError as error:
        raise Exception('BSN: Failed to retrieve persoon data from BSN.') from error

    if bsn_result['Geboortedatum'].Werkelijk[:4] != year_of_birth:
        raise Exception('BSN: Failed because year of birth not identical.')

    return {
        'firstNames': bsn_result.get('Voornamen', ''),
        'surname': bsn_result.get('Geslachtsnaam', ''),
        'prefixSurname': bsn_result.get('VoorvoegselGeslachtsnaam', '')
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
    box = nacl.public.SealedBox(
        nacl.public.PublicKey(public_key, encoder=HexEncoder)
    )
    return box.encrypt(value.encode(), encoder=HexEncoder).decode("utf-8")

def encrypt_request(data, public_key):
    return {
        'firstNames': {
            'Werkelijk': encrypt_value(data["firstNames"]["Werkelijk"], public_key)
        }, 
        'surname': {
            'Werkelijk': encrypt_value(data["surname"]["Werkelijk"], public_key)
        }, 
        'prefixSurname': {
            'Werkelijk': encrypt_value(data["prefixSurname"]["Werkelijk"], public_key)
        }
    }
