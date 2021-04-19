import re
from dataclasses import dataclass
from typing import Tuple, Union, List
from unidecode import unidecode

_DATUM_REGEXS = [
    re.compile("[12][0-9]{7}"),  # jjjjmmdd
    re.compile("[12][0-9]{5}00"),  # jjjjmm00
    re.compile("[12][0-9]{3}0000"),  # jjjj0000
    re.compile("0{8}"),  # 00000000
]

_BSN_REGEX = re.compile("[0-9]{9}")
_VOORNAMEN_REGEX = re.compile("[a-zA-Z]+( [a-zA-Z]+)*")
_LETTER_REGEX = re.compile("[a-zA-Z]")
_ADELIJKE_TITEL_REGEX = re.compile("[a-zA-Z ]{0,10}")
_ALPHA_REGEX = re.compile("[a-zA-Z _.',]+")
_NUMBER_REGEX = re.compile("[0-9]+")
_ALPHA_NUMBER_REGEX = re.compile("[0-9A-Za-z ,.'-]+")
_POSTCODE_REGEX = re.compile("[0-9]{4}[A-Z]{2}")


def validate_bsn(bsn: str) -> Tuple[bool, Union[str, None]]:
    if not bsn:
        return False, "geen bsn opgegeven"
    if _BSN_REGEX.fullmatch(bsn) is None:
        return False, "bsn voldoet niet aan format"

    tot = sum([int(dec) * mul for dec, mul in zip(bsn, range(9, 1, -1))])
    # Add the last digit * -1
    tot += int(bsn[8]) * -1
    # result should be divisible by eleven
    if tot % 11 != 0:
        return False, "bsn voldoet niet aan 11-test"

    return True, None


@dataclass(frozen=True)
class Persoon:  # pylint: disable=too-many-instance-attributes
    """
    The Persoon object, containing the attributes
    that can be passed into the verify / retrieve service
    """

    BSN: str = ""  # pylint: disable=invalid-name
    Voornamen: str = ""  # pylint: disable=invalid-name
    Voorletter: str = ""  # pylint: disable=invalid-name
    VoorvoegselGeslachtsnaam: str = ""  # pylint: disable=invalid-name
    Geslachtsnaam: str = ""  # pylint: disable=invalid-name
    Geboortedatum: str = ""  # pylint: disable=invalid-name
    Geboorteplaats: str = ""  # pylint: disable=invalid-name
    Geboorteland: str = ""  # pylint: disable=invalid-name
    Geslachtsaanduiding: str = ""  # pylint: disable=invalid-name

    def normalized(self):
        """
        Return a new Persoon with all diacritical characters replaced with ASCII versions of them
        """
        return Persoon(
            BSN=self.BSN,
            Voornamen=unidecode(self.Voornamen),
            Voorletter=unidecode(self.Voorletter),
            VoorvoegselGeslachtsnaam=unidecode(self.VoorvoegselGeslachtsnaam),
            Geslachtsnaam=unidecode(self.Geslachtsnaam),
            Geboortedatum=self.Geboortedatum,
            Geboorteplaats=unidecode(self.Geboorteplaats),
            Geboorteland=unidecode(self.Geboorteland),
            Geslachtsaanduiding=self.Geslachtsaanduiding,
        )

    def validate(self) -> Tuple[bool, List[str]]:  # pylint: disable=too-many-branches
        errors: List[str] = []

        okay, error = validate_bsn(self.BSN)
        if not okay:
            errors.append(error)

        persoon = self.normalized()

        if persoon.Voornamen:
            if len(persoon.Voornamen) > 200:
                errors.append("voornamen te lang")
            if _VOORNAMEN_REGEX.fullmatch(persoon.Voornamen) is None:
                errors.append("voornamen voldoen niet aan patroon")

        if persoon.Voorletter:
            if len(persoon.Voorletter) > 1:
                errors.append("voorletter mag maar 1 letter lang zijn")
            if _LETTER_REGEX.fullmatch(persoon.Voorletter) is None:
                errors.append("voorletters voldoet niet aan patroon")

        if persoon.VoorvoegselGeslachtsnaam:
            if len(persoon.VoorvoegselGeslachtsnaam) > 10:
                errors.append("voorvoegsel geslachtsnaam is te lang")
            if _ALPHA_REGEX.fullmatch(persoon.VoorvoegselGeslachtsnaam) is None:
                errors.append("voorvoegsel geslachtsnaam voldoet niet aan patroon")
            if not persoon.Geslachtsnaam:
                errors.append(
                    "voorvoegsel geslachtsnaam kan niet worden gegeven zonder geslachtsnaam"
                )

        if persoon.Geslachtsnaam:
            if len(persoon.Geslachtsnaam) > 200:
                errors.append("geslachtsnaam te lang")
            if _ALPHA_REGEX.fullmatch(persoon.Geslachtsnaam) is None:
                errors.append("geslachtsnaam voldoet niet aan patroon")

        if persoon.Geboortedatum:
            if all(
                map(lambda r: r.fullmatch(persoon.Geboortedatum) is None, _DATUM_REGEXS)
            ):
                errors.append("ongeldige geboortedatum")

        if persoon.Geboorteplaats:
            if len(persoon.Geboorteplaats) > 40:
                errors.append("geboorteplaats is te lang")
            if _ALPHA_REGEX.fullmatch(persoon.Geboorteplaats) is None:
                errors.append("geboorteplaats voldoet niet aan patroon")

        if persoon.Geboorteland:
            if len(persoon.Geboorteland) > 40:
                errors.append("geboorteland is te lang")
            if _ALPHA_REGEX.fullmatch(persoon.Geboorteland) is None:
                errors.append("geboorteland voldoet niet aan patroon")

        if persoon.Geslachtsaanduiding and persoon.Geslachtsaanduiding not in [
            "V",
            "M",
            "O",
        ]:
            errors.append("ongeldige geslachtsaanduiding")

        return len(errors) == 0, errors


@dataclass(frozen=True)
class Adres:
    """
    The Adres object,
    containing the attributes that can be passed into the verify / retrieve service.
    """

    GemeenteVanInschrijving: str = ""  # pylint: disable=invalid-name
    Straatnaam: str = ""  # pylint: disable=invalid-name
    Huisnummer: str = ""  # pylint: disable=invalid-name
    Huisletter: str = ""  # pylint: disable=invalid-name
    Huisnummertoevoeging: str = ""  # pylint: disable=invalid-name
    AanduidingBijHuisnummer: str = ""  # pylint: disable=invalid-name
    Postcode: str = ""  # pylint: disable=invalid-name

    def normalized(self):
        """
        Return a copy of this Adres with all text fields uni-decoded
        """
        return Adres(
            GemeenteVanInschrijving=unidecode(self.GemeenteVanInschrijving),
            Straatnaam=unidecode(self.Straatnaam),
            Huisnummer=self.Huisnummer,
            Huisletter=unidecode(self.Huisletter),
            Huisnummertoevoeging=unidecode(self.Huisnummertoevoeging),
            AanduidingBijHuisnummer=unidecode(self.AanduidingBijHuisnummer),
            Postcode=self.Postcode,
        )

    def validate(self) -> Tuple[bool, List[str]]:  # pylint: disable=too-many-branches
        errors: List[str] = []

        addr = self.normalized()

        if addr.GemeenteVanInschrijving:
            if len(addr.GemeenteVanInschrijving) > 40:
                errors.append("gemeente van inschrijving is te lang")
            if _ALPHA_REGEX.fullmatch(addr.GemeenteVanInschrijving) is None:
                errors.append("gemeente van inschrijving voldoet niet aan patroon")

        if addr.Straatnaam:
            if len(addr.Straatnaam) > 40:
                errors.append("straatnaam is te lang")
            if _ALPHA_NUMBER_REGEX.fullmatch(addr.Straatnaam) is None:
                errors.append("straatnaam voldoet niet aan patroon")

        if addr.Huisnummer:
            if len(addr.Huisnummer) > 5:
                errors.append("huisnummer is te lang")
            if _NUMBER_REGEX.fullmatch(addr.Huisnummer) is None:
                errors.append("huisnummer voldoet niet aan patroon")

        if addr.Huisletter:
            if len(addr.Huisletter) > 1:
                errors.append("huisletter is te lang")
            if _LETTER_REGEX.fullmatch(addr.Huisletter) is None:
                errors.append("huisletter voldoet niet aan patroon")

        if addr.Huisnummertoevoeging:
            if len(addr.Huisnummertoevoeging) > 12:
                errors.append("huisnummer toevoeging is te lang")
            if _ALPHA_NUMBER_REGEX.fullmatch(addr.Huisnummertoevoeging) is None:
                errors.append("huisnummer toevoeging voldoet niet aan patroon")

        if addr.AanduidingBijHuisnummer:
            if len(addr.AanduidingBijHuisnummer) > 2:
                errors.append("aanduiding bij huisnummer is te lang")
            if addr.AanduidingBijHuisnummer not in ["by", "to"]:
                errors.append("aanduiding bij huisnummenr niet bij of to")

        if addr.Postcode:
            if len(addr.Postcode) > 6:
                errors.append("postcode is te lang")
            if _POSTCODE_REGEX.fullmatch(addr.Postcode) is None:
                errors.append("postcode voldoet niet aan patroon")

        return len(errors) == 0, errors


@dataclass(frozen=True)
class Resultaat:
    """
    The result for an attribute as these are
    """

    Afwijkend: bool  # pylint: disable=invalid-name
    Opgegeven: str  # pylint: disable=invalid-name
    Werkelijk: str  # pylint: disable=invalid-name


@dataclass(frozen=True)
class Melding:
    """
    The error message that may have come up
    """

    Soort: str  # pylint: disable=invalid-name
    Code: str  # pylint: disable=invalid-name
