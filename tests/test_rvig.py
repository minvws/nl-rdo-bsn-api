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
    requests_mock.post(
        url=RVIG_URL, text=read_file(f"{current_path}/rvig/999995571.xml")
    )
    assert rvig.get_pii_from_rvig("999995571") == {
        "Geboortedatum": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="19870401"
        ),
        "GemeenteVanInschrijving": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="Den Haag"
        ),
        "AdelijkeTitel": Resultaat(Afwijkend=None, Opgegeven=None, Werkelijk="PS"),
        "Geslachtsaanduiding": Resultaat(Afwijkend=None, Opgegeven=None, Werkelijk="V"),
        "Geslachtsnaam": Resultaat(Afwijkend=None, Opgegeven=None, Werkelijk="Goede"),
        "Postcode": Resultaat(Afwijkend=None, Opgegeven=None, Werkelijk="1234AB"),
        "Voornamen": Resultaat(Afwijkend=None, Opgegeven=None, Werkelijk="Naomi"),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="van het"
        ),
        "Woonplaatsnaam": Resultaat(
            Afwijkend=None, Opgegeven=None, Werkelijk="Amsterdam"
        ),
    }
