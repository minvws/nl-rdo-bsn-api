from typing import Tuple, Union, List, Dict
from functools import lru_cache
import logging

from zeep.xsd import ComplexType

from bsn_to_name.sbvz import AbstractSecureSOAPService
from bsn_to_name.bsn.models import Persoon, Adres, Resultaat, Melding, validate_bsn

_OPVRAGENPERSOONSGEGEVENS_WSDL = 'opvragenpersoonsgegevens.wsdl'

_ZOEKPADEN = [
    ['Persoon.BSN', 'Persoon.Geboortedatum', 'Persoon.Geslachtsaanduiding', 'Adres.Huisnummer', 'Adres.Postcode'],
    ['Persoon.BSN', 'Persoon.Geslachtsnaam', 'Persoon.Geboortedatum', 'Persoon.Geslachtsaanduiding'],
]

_NAMESPACE = 'ns0'


def _has_all_in_paths(paths: List[str], vraag: ComplexType) -> bool:
    vraag_cursor = vraag
    for path in paths:
        branches = path.split('.')
        for branch in branches:
            if branch not in vraag_cursor:
                return False
            vraag_cursor = vraag_cursor[branch]
            if vraag_cursor is None or vraag_cursor == '':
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
    if response.Resultaat == 'G':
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
    raise ValueError(';'.join([repr(m) for m in messages]))


class InvalidSearchPathException(Exception):
    def __init__(self, obj: ComplexType):
        used = [
            key
            for branch in obj
            if obj[branch] is not None
            for key in obj[branch]
            if obj[branch][key] is not None and obj[branch][key] != ''
        ]
        msg = f'cannot use search path consisting of {"+".join(used)} only'
        super().__init__(msg)


# class BSNOpvragenVerifierenService(AbstractSecureSOAPService):
#     """
#     BSN Service to validate and retrieve person details.
#     """

#     def __init__(self):
#         super().__init__("bsn", _OPVRAGENVERIFIEREN_WSDL)

#     def init_service(self):
#         self.service = self.client.service.OpvragenVerifieren

#     @lru_cache(maxsize=7)
#     def test(self, persoon: Persoon, adres: Union[Adres, None] = None) -> Dict[str, Resultaat]:
#         """
#         Makes a validation and retrieve API call for the given person and (potential) address.

#         persoon: a models.Persoon containing the required personal details
#         adres: if given, should contain the required adres fields

#         Returns a bool and a dictionary of models.Resultaat values. The bool indicates if any of the given persoon or
#         adres attributes where different than the ones registered at BVBSN. The resultaat values indicate the original
#         value (or '' if not given) and the actual value. They also indicate if the actual value differs from the
#         requested value.
#         """

#         okay, errors = persoon.validate()
#         if adres is not None:
#             adres_okay, adres_errors = adres.validate()
#             okay = okay and adres_okay
#             errors.extend(adres_errors)
#         if not okay:
#             raise ValueError(';'.join(errors))

#         persoon_vraag = self.factory.VraagTypePersoon(
#             BSN=persoon.BSN,
#             Voornamen=persoon.Voornamen,
#             Voorletter=persoon.Voorletter,
#             VoorvoegselGeslachtsnaam=persoon.VoorvoegselGeslachtsnaam,
#             Geslachtsnaam=persoon.Geslachtsnaam,
#             Geboortedatum=persoon.Geboortedatum,
#             Geboorteplaats=persoon.Geboorteplaats,
#             Geboorteland=persoon.Geboorteland,
#             Geslachtsaanduiding=persoon.Geslachtsaanduiding,
#         )
#         adres_vraag = (
#             self.factory.VraagTypeAdres(
#                 GemeenteVanInschrijving=adres.GemeenteVanInschrijving,
#                 Straatnaam=adres.Straatnaam,
#                 Huisnummer=adres.Huisnummer,
#                 Huisletter=adres.Huisletter,
#                 Huisnummertoevoeging=adres.Huisnummertoevoeging,
#                 AanduidingBijHuisnummer=adres.AanduidingBijHuisnummer,
#                 Postcode=adres.Postcode,
#             )
#             if adres is not None
#             else None
#         )

#         vraag = self.factory.OpvragenVerifierenVraagType(Persoon=persoon_vraag, Adres=adres_vraag)
#         if not _check_zoekpaden(vraag):
#             raise InvalidSearchPathException(vraag)

#         message = self.factory.OpvragenVerifierenVraagBericht(Vraag=vraag)
#         result = self.call_api(message)
#         _check_error_messages(result)

#         afwijkingen_persoon = _extract_afwijkingen(persoon_vraag, result.Antwoord.Persoon)
#         afwijkingen_adres = _extract_afwijkingen(adres_vraag, result.Antwoord.Adres)
#         afwijkingen = dict([*afwijkingen_persoon, *afwijkingen_adres])
#         return afwijkingen


class BSNOpvragenService(AbstractSecureSOAPService):
    def __init__(self):
        """
        config: a configparser.ConfigParser containing the BSN details required.
        """
        super().__init__("bsn", _OPVRAGENPERSOONSGEGEVENS_WSDL)

    def init_service(self):
        self.service = self.client.service.OpvragenPersoonsgegevens

    @lru_cache(maxsize=7)
    def request(self, bsn: str) -> Dict[str, Resultaat]:
        okay, error = validate_bsn(bsn)
        if not okay:
            raise ValueError(error)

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

        results = [t for branch in result.Antwoord for t in _extract_afwijkingen(None, result.Antwoord[branch])]
        return dict(results)
