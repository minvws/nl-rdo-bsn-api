from pathlib import Path
from typing import Union
from bsn_to_name.bsn.models import Resultaat
from bsn_to_name.rvig import rvig
from bsn_to_name import config

RVIG_PATH = ""
RVIG_URL = f"http://localhost:8001/gba-v/online/lo3services/adhoc"


def read_file(path: Union[str, Path], encoding: str = "UTF-8") -> str:
    with open(path, "rb") as file_handle:
        return file_handle.read().decode(encoding)


def test_get_pii_happy_flow(requests_mock, current_path, client):
    config.config["DEFAULT"]["APP_MODE"] = "HKVI"
    config.config["DEFAULT"]["BSN_SERVICE"] = "SBVZ"
    requests_mock.post(
        url=RVIG_URL, text=read_file(f"{current_path}/rvig/999995571.xml")
    )
    assert rvig.get_pii_from_rvig("999995571") == {
        # Categorie 01    Persoon
        "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Naomi"),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="van het"
        ),
        "AanduidingNaamgebruik": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="E"
        ),
        "Geslachtsaanduiding": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="V"),
        "Geslachtsnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Goede"),
        "AdelijkeTitel": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=""),
        "Geboortedatum": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="19870401"
        ),
        # Categorie 05    Huwelijk/geregistreerd partnerschap
        "GeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Peters"
        ),
        "VoorvoegselGeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="van"
        ),
        # Categorie 08    Verblijfplaats
        "Straatnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Bananenweg"),
        "Huisnummer": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="66"),
        "Huisletter": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="A"),
        "Huisnummertoevoeging": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="by"
        ),
        "AanduidingBijHuisnummer": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="B"
        ),
        "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="1234AB"),
        "Woonplaatsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Den Haag"
        ),
        "Locatiebeschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Middelste gebouw"
        ),
        "LandAdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Duitsland"
        ),
        "Regel1AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Pariser Platz"
        ),
        "Regel2AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="10117 Berlin"
        ),
        "Regel3AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Platz"
        ),
        "GemeenteVanInschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=None
        ),
    }


def test_get_pii_marriage_flow(requests_mock, current_path, client):
    config.config["DEFAULT"]["APP_MODE"] = "HKVI"
    config.config["DEFAULT"]["BSN_SERVICE"] = "SBVZ"
    requests_mock.post(
        url=RVIG_URL, text=read_file(f"{current_path}/rvig/999995571_marriage.xml")
    )
    assert rvig.get_pii_from_rvig("999995571") == {
        # Categorie 01    Persoon
        "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Naomi"),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="van het"
        ),
        "AanduidingNaamgebruik": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="V"
        ),
        "Geslachtsaanduiding": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="V"),
        "Geslachtsnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Goede"),
        "AdelijkeTitel": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=""),
        "Geboortedatum": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="19870401"
        ),
        # Categorie 05    Huwelijk/geregistreerd partnerschap
        "GeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Laatste"
        ),
        "VoorvoegselGeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="ja"
        ),
        # Categorie 08    Verblijfplaats
        "Straatnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Bananenweg"),
        "Huisnummer": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="66"),
        "Huisletter": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="A"),
        "Huisnummertoevoeging": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="by"
        ),
        "AanduidingBijHuisnummer": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="B"
        ),
        "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="1234AB"),
        "Woonplaatsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Den Haag"
        ),
        "Locatiebeschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Middelste gebouw"
        ),
        "LandAdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Duitsland"
        ),
        "Regel1AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Pariser Platz"
        ),
        "Regel2AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="10117 Berlin"
        ),
        "Regel3AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Platz"
        ),
        "GemeenteVanInschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=None
        ),
    }


def test_get_pii_marriage_flow_extra(requests_mock, current_path, client):
    config.config["DEFAULT"]["APP_MODE"] = "HKVI"
    config.config["DEFAULT"]["BSN_SERVICE"] = "SBVZ"
    requests_mock.post(
        url=RVIG_URL, text=read_file(f"{current_path}/rvig/999995571_marriage_710.xml")
    )
    assert rvig.get_pii_from_rvig("999995571") == {
        # Categorie 01    Persoon
        "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Naomi"),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="van het"
        ),
        "AanduidingNaamgebruik": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="V"
        ),
        "Geslachtsaanduiding": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="V"),
        "Geslachtsnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Goede"),
        "AdelijkeTitel": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=""),
        "Geboortedatum": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="19870401"
        ),
        # Categorie 05    Huwelijk/geregistreerd partnerschap
        "GeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Laatste"
        ),
        "VoorvoegselGeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="ja"
        ),
        # Categorie 08    Verblijfplaats
        "Straatnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Bananenweg"),
        "Huisnummer": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="66"),
        "Huisletter": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="A"),
        "Huisnummertoevoeging": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="by"
        ),
        "AanduidingBijHuisnummer": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="B"
        ),
        "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="1234AB"),
        "Woonplaatsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Den Haag"
        ),
        "Locatiebeschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Middelste gebouw"
        ),
        "LandAdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Duitsland"
        ),
        "Regel1AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Pariser Platz"
        ),
        "Regel2AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="10117 Berlin"
        ),
        "Regel3AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk="Platz"
        ),
        "GemeenteVanInschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=None
        ),
    }
