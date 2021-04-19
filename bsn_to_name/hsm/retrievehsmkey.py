from logging import warning
from typing import List, Tuple

from functools import lru_cache

import nacl.hash
from nacl.encoding import HexEncoder

from bsn_to_name.hsm.hardware_security_module import HarrieCrypto
from bsn_to_name.config import config


class RetrieveHSMKey:
    def __init__(self):
        self.harriecrypto = HarrieCrypto()

    @staticmethod
    def _compute_key_id(key: str) -> str:
        """
        Compute the key_id using the provided key.
        returns a hash sum
        """
        return nacl.hash.blake2b(key.encode(), encoder=HexEncoder).decode()

    def get_all_keys(self):
        keylist = self._get_stored_keys_from_hsm()
        try:
            file_key = self.rawkey_from_file()
            keylist[file_key[0]] = file_key[1]
        except IOError:
            warning("Cannot open keyfile %s")
        except KeyError:
            # No ec_priv_key_file is defined
            pass
        return keylist

    def _get_stored_keys_from_hsm(self):
        """
        obtains ec keys from the HSM
        """
        dbkeys = self.harriecrypto.get_aes_keys()
        return dbkeys

    @lru_cache
    def _get_stored_key_from_hsm(self, aes_key_id: str) -> List[str]:
        """
        Obtains an EC key from the HSM based on the aes_key_id given
        """
        dbkey = self.harriecrypto.get_aes_key(aes_key_id)
        kid = self._compute_key_id(dbkey)

        if not kid == aes_key_id:
            raise KeyError(
                "computed key id and label de not match for label: "
                "{}".format(aes_key_id)
            )

        return kid, dbkey

    def rawkey_from_file(
        self, filename_ini_value: str = "ec_priv_key_file", section: str = "DEFAULT"
    ) -> Tuple[str, str]:
        """
        Retrieve key from file defined in config DEFAULT.
        returns the key
        """
        keyfile = config[section][filename_ini_value]
        try:
            with open(keyfile, "r") as infile:
                rawkey = infile.read().strip()
        except IOError as error:
            raise IOError(
                "Fatal: {} file could not be read. " "Aborting.".format(keyfile), error
            ) from error

        return self._compute_key_id(rawkey), rawkey

    def retrieve_rawkey(
        self, key_id: str = None, filename: str = None
    ) -> Tuple[str, str]:
        """
        Retrieve key given the key_id.
        returns the specified key.
        """
        if key_id is None:
            if filename is None:
                raise RuntimeError(
                    "no key specifications have been identified"
                    " to retrieve the key. Specify either a "
                    "key_id or filename"
                )
            return self.rawkey_from_file(filename)

        kid, rawkey = self._get_stored_key_from_hsm(key_id)
        return kid, rawkey
