from os.path import isfile
from os import urandom

from Crypto.Protocol.KDF import PBKDF2  # nosec we use pycryptodome, not pyCrypto. Bandit false positive.
from Crypto.Cipher.AES import new, MODE_CBC  # nosec we use pycryptodome, not pyCrypto. Bandit false positive.
from Crypto.Hash import SHA512  # nosec we use pycryptodome, not pyCrypto. Bandit false positive.



def _get_salt(saltfile):
    """
    Gets a salt by reading it from a saltfile. If the saltfile does not exist,
    it will be created. The salt will be used as salt for PBKDF2
    """
    # Create salt file if it does not exist
    if not isfile(saltfile):
        salt = urandom(16)
        with open(saltfile, 'wb') as file_descriptor:
            file_descriptor.write(salt)
    # Get salt value from salt file
    with open(saltfile, 'rb') as file_descriptor:
        salt = file_descriptor.read()
        return salt


def derive_key_material(passphrase, saltfile):
    """
    returns aes key material derived with PBKDF2 from a passphrase; using salt
    from a file
    """
    salt = _get_salt(saltfile)
    return PBKDF2(passphrase, salt, 16, count=1000000, hmac_hash_module=SHA512)


def create_pinfile(pinfilename, derived_key, pincode):
    """
    Saves pincode in an AES encrypted pinfile, based on a PBKDF2 passphrase
    """
    aes_iv = urandom(16)
    aeskey = new(derived_key, MODE_CBC, iv=aes_iv)
    padlength = 16 - (len(pincode)+1 % 16)
    padding = urandom(padlength)
    padded_pincode = pincode + b"\0" + padding

    ciphertext = aeskey.encrypt(padded_pincode)

    with open(pinfilename, 'wb') as file_descriptor:
        file_descriptor.write(aes_iv)
        file_descriptor.write(ciphertext)


def read_pinfile(pinfilename, derived_key):
    """
    Reads a pincode from an AES encrypted pinfile based on a PBKDF2 passphrase
    """
    with open(pinfilename, 'rb') as file_descriptor:
        aes_iv = file_descriptor.read(16)
        ciphertext = file_descriptor.read()

    aeskey = new(derived_key, MODE_CBC, iv=aes_iv)

    plaintext = aeskey.decrypt(ciphertext)
    return plaintext.split(b'\0')[0]
