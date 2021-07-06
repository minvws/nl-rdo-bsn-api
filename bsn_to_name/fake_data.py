from bsn_to_name.bsn.models import Resultaat

FAKE_DATA = {
    # Categorie 01    Persoon
    "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Voornaam"),
    "AanduidingNaamgebruik": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="E"),
    "VoorvoegselGeslachtsnaam": Resultaat(
        Opgegeven=None, Afwijkend=None, Werkelijk="Tussenvoegsel"
    ),
    "Geslachtsaanduiding": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="V"),
    "Geslachtsnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Achternaam"),
    "AdelijkeTitel": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="PS"),
    "Geboortedatum": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="19700501"),
    # Categorie 05    Huwelijk/geregistreerd partnerschap
    "GeslachtsnaamPartner": Resultaat(
        Opgegeven=None, Afwijkend=None, Werkelijk="Peters"
    ),
    "VoorvoegselGeslachtsnaamPartner": Resultaat(
        Opgegeven=None, Afwijkend=None, Werkelijk="van"
    ),
    # Categorie 08    Verblijfplaats
    "Straatnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Banenenweg"),
    "Huisnummer": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="66"),
    "Huisletter": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="A"),
    "Huisnummertoevoeging": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="B"),
    "AanduidingBijHuisnummer": Resultaat(
        Opgegeven=None, Afwijkend=None, Werkelijk="by"
    ),
    "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="1234AB"),
    "Woonplaatsnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk="Amsterdam"),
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
}
