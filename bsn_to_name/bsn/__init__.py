from typing import Tuple, Union, List, Dict
from functools import lru_cache

from zeep.xsd import ComplexType

from bsn_to_name.sbvz import AbstractSecureSOAPService
from bsn_to_name.bsn.models import Melding, Resultaat, validate_bsn


class ErrorMessageException(Exception):
    pass


class ConnectionErrorException(Exception):
    pass


_OPVRAGENPERSOONSGEGEVENS_WSDL = "opvragenpersoonsgegevens.wsdl"

_ZOEKPADEN = [
    [
        "Persoon.BSN",
        "Persoon.Geboortedatum",
        "Persoon.Geslachtsaanduiding",
        "Adres.Huisnummer",
        "Adres.Postcode",
    ],
    [
        "Persoon.BSN",
        "Persoon.Geslachtsnaam",
        "Persoon.Geboortedatum",
        "Persoon.Geslachtsaanduiding",
    ],
]

_NAMESPACE = "ns0"


def _has_all_in_paths(paths: List[str], vraag: ComplexType) -> bool:
    vraag_cursor = vraag
    for path in paths:
        branches = path.split(".")
        for branch in branches:
            if branch not in vraag_cursor:
                return False
            vraag_cursor = vraag_cursor[branch]
            if vraag_cursor is None or vraag_cursor == "":
                return False
        vraag_cursor = vraag
    return True


def _check_zoekpaden(vraag: ComplexType) -> bool:
    for search_path in _ZOEKPADEN[1:]:
        if _has_all_in_paths(search_path, vraag):
            return True
    return False


def _extract_afwijkingen(
    vraag: Union[ComplexType, None], antwoord: Union[ComplexType, None]
) -> List[Tuple[str, Resultaat]]:
    result: List[Tuple[str, Resultaat]] = []
    if antwoord is None:
        if vraag is None:
            return result

        for attr in vraag:
            # fmt: off
            # Formatted on request
            result.append(
                (
                    attr,
                    Resultaat(
                        Afwijkend=True,
                        Opgegeven=vraag[attr],
                        Werkelijk=''
                    )
                )
            )
            # fmt: on
        return result

    for attr in antwoord:
        # fmt: off
        # Formatted on request
        opgegeven = vraag[attr] if vraag is not None and attr in vraag else ''

        if antwoord[attr] is None:
            result.append(
                (
                    attr,
                    Resultaat(
                        Afwijkend=True,
                        Opgegeven=opgegeven,
                        Werkelijk=None
                    )
                )
            )
            continue
        if antwoord[attr] == '':
            result.append(
                (
                    attr,
                    Resultaat(
                        Afwijkend=opgegeven == '',
                        Opgegeven=opgegeven,
                        Werkelijk=''
                    )
                )
            )
            continue
        if 'Afwijkend' not in antwoord[attr]:
            result.append(
                (
                    attr,
                    Resultaat(
                        Afwijkend=opgegeven != antwoord[attr],
                        Opgegeven=opgegeven,
                        Werkelijk=antwoord[attr]
                    )
                )
            )
            continue

        result.append(
            (
                attr,
                Resultaat(
                    Afwijkend=antwoord[attr]['Afwijkend'],
                    Opgegeven=opgegeven,
                    Werkelijk=antwoord[attr]['_value_1']
                ),
            )
        )

        # fmt: on
    return result


def _check_error_messages(response: ComplexType) -> None:
    if response.Resultaat == "G":
        return

    messages: List[Melding] = []
    for melding in response.Melding:
        # fmt: off
        # formatted on request
        messages.append(
            Melding(
                Soort=melding.Soort,
                Code=melding.Code
            )
        )
        # fmt: on
    raise ErrorMessageException(";".join([repr(m) for m in messages]))


class InvalidSearchPathException(Exception):
    def __init__(self, obj: ComplexType):
        used = [
            key
            for branch in obj
            if obj[branch] is not None
            for key in obj[branch]
            if obj[branch][key] is not None and obj[branch][key] != ""
        ]
        msg = f'cannot use search path consisting of {"+".join(used)} only'
        super().__init__(msg)


class BSNOpvragenService(AbstractSecureSOAPService):
    def __init__(self):
        """
        config: a configparser.ConfigParser containing the BSN details required.
        """
        super().__init__("DEFAULT", _OPVRAGENPERSOONSGEGEVENS_WSDL)

    def init_service(self):
        self.service = self.client.service.OpvragenPersoonsgegevens

    @lru_cache(maxsize=7)
    def request(self, bsn: str) -> Dict[str, Resultaat]:
        okay, error = validate_bsn(bsn)
        if not okay:
            raise ConnectionErrorException(error)

        message = self.factory.OpvragenPersoonsgegevensVraagBericht(
            # fmt: off
            # formatted on request
            Vraag=self.factory.OpvragenPersoonsgegevensVraagType(
                BSN=bsn
            )
            # fmt: on
        )
        result = self.call_api(message)
        _check_error_messages(result)

        results = [
            t
            for branch in result.Antwoord
            for t in _extract_afwijkingen(None, result.Antwoord[branch])
        ]
        return dict(results)
