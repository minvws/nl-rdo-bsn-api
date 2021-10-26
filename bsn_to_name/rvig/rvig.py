from requests import Session
from requests.auth import HTTPBasicAuth
from zeep import Client
from zeep.transports import Transport
from bsn_to_name.constants import MONSTER_ROOT
from bsn_to_name.bsn.models import Resultaat
from bsn_to_name import exceptions
from bsn_to_name.config import config


def create_rvig_client():
    session = Session()
    session.verify = False
    session.cert = config["RVIG"]["CERT"]
    session.auth = HTTPBasicAuth(
        username=config["RVIG"]["USERNAME"], password=config["RVIG"]["PASSWORD"]
    )
    transport = Transport(session=session)
    environment = config["RVIG"]["ENVIRONMENT"]
    wsdl = f"{MONSTER_ROOT}/bsn_to_name/rvig/{environment}_LrdPlus1_1.wsdl"
    _client = Client(wsdl=wsdl, transport=transport)
    _factory = _client.type_factory("ns0")

    return _client, _factory


def change_rvig_password(password: str):
    client, factory = create_rvig_client()
    if not factory:
        raise Exception("Failed to create RVIG client")

    change_password_response = client.service.changePassword(password)
    return change_password_response


def deal_with_error_codes(vraag_response) -> None:
    """
    <resultaat>
        <code>0</code>
        <letter>A</letter>
        <omschrijving>Aantal: 1.</omschrijving>
        <referentie>94937850</referentie>
    </resultaat>
    """
    res = vraag_response.vraagReturn.resultaat

    # No error. All good.
    if res.code == 0:
        return None

    error_message = (
        f"RVIG fout. Code: {res.code}, Letter: {res.letter}, "
        f"Omschrijving: {res.omschrijving}, Referentie: {res.referentie}"
    )
    if res.code in {33, 35}:
        # 33: Geen gegevens gevonden
        # 35: Geen verstrekking vanwege indicatie geheim
        raise exceptions.BsnNotFoundException()
    raise exceptions.ConnectionErrorException(error_message)


def convert_to_int(value):
    try:
        return int(value)
    except ValueError:
        return 0


def get_waarde_from_item(item, nummer):
    for element in item:
        if element.nummer == nummer:
            return element.waarde

    return ""


def get_pii_from_rvig(bsn: str):
    """
    WSDL Specificatie en mogelijke foutcodes: Zie bijlage C 7.3 van: Page 694
    Note: See Page 232 for a overview of all elements + codes
    https://www.rvig.nl/documenten/publicaties/2020/10/05/logisch-ontwerp-gba-versie-3.13a

    Testomgeving:
    https://www.rvig.nl/documenten/richtlijnen/2015/05/04/aansluitinstructies-proefomgeving-gba-v-online-lo3-adhoc-service

    WSDL Bestand:
    https://www.rvig.nl/documenten/publicaties/2015/11/05/wsdl-bestand

    Testnummers:
    https://www.rvig.nl/documenten/richtlijnen/2018/09/20/testnummers-inclusief-omnummertabel-gba-v

    Stuur een AdHocVraag met een 35.95.70 (Rubrieknummer adresgeoriënteerd)
    Burgerservicenummer naar GBA/RVIG.

    Note: the cert should not have apostrophes in the name.

    :param bsn:
    :return:
    """
    client, factory = create_rvig_client()
    if not factory:
        raise Exception("Failed to create RVIG client")

    zoekvraag = factory.Vraag(
        parameters=[{"item": [{"zoekwaarde": bsn, "rubrieknummer": 10120}]}],
        masker=[
            {
                "item": [
                    # Categorie 01    Persoon
                    # 10210          Voornamen
                    10210,
                    # 10230          Voorvoegsel geslachtsnaam
                    10230,
                    # 10240          Geslachtsnaam
                    10240,
                    # 10310          Geboortedatum
                    10310,
                    # 10410          Geslachtsaanduiding
                    10410,
                    # 16110          Aanduiding naamgebruik
                    16110,
                    # Categorie 05    Huwelijk/geregistreerd partnerschap
                    # 50230          voorvoegsel geslachtsnaam partner
                    50230,
                    # 50240          geslachtsnaam partner
                    50240,
                    # 50610          datum huwelijkssluiting
                    50610,
                    # 50710          datum huwelijksontbinding
                    50710,
                    # Categorie 08    Verblijfplaats
                    # 81110          Straatnaam
                    81110,
                    # 81120          Huisnummer
                    81120,
                    # 81130          Huisletter
                    81130,
                    # 81140          Huisnummertoevoeging
                    81140,
                    # 81150          Aanduiding bij huisnummer
                    81150,
                    # 81160          Postcode
                    81160,
                    # 81170          Woonplaatsnaam
                    81170,
                    # 81210          Locatiebeschrijving
                    81210,
                    # 81310          Land adres buitenland
                    81310,
                    # 81330          Regel 1 adres buitenland
                    81330,
                    # 81340          Regel 2 adres buitenland
                    81350,
                    # 102.20 Adelijke titel
                ]
            }
        ],
    )
    antwoord = client.service.vraag(zoekvraag)
    result = client.get_element("ns0:vraagResponse")(antwoord)
    deal_with_error_codes(result)
    return _unpack_rvig_result(result)


def _unpack_rvig_result(result):
    voornamen = ""
    geslachtsnaam = ""
    geboortedatum = ""
    postcode = ""
    woonplaatsnaam = ""
    adel_titel = ""
    geslachtsaanduiding = ""
    infix = ""
    infix_partner = ""
    designation_name = ""
    marriage_date = ""
    surname_partner = ""
    street_name = ""
    house_number = ""
    house_letter = ""
    house_number_additional = ""
    info_house_number = ""
    location_information = ""
    country_address_foreign = ""
    first_row_foreign_address = ""
    second_row_foreign_address = ""
    third_row_foreign_address = ""

    # Requesting the 'aanduiding naamgebruik' first,
    # so we can grab the latest partner name in one go.
    # This way we don't have to make assumptions based
    # on the order of the data items coming from RVIG
    for persoonslijst in result.vraagReturn.persoonslijsten.item:
        for categoriestapel in persoonslijst.categoriestapels.item:
            for categorievoorkomen in categoriestapel.categorievoorkomens.item:
                if categorievoorkomen.categorienummer == 1:
                    designation_name = get_waarde_from_item(
                        categorievoorkomen.elementen.item, 6110
                    )

    for persoonslijst in result.vraagReturn.persoonslijsten.item:
        for categoriestapel in persoonslijst.categoriestapels.item:
            for categorievoorkomen in categoriestapel.categorievoorkomens.item:
                # Categorie 01    Persoon
                if categorievoorkomen.categorienummer == 1:
                    for element in categorievoorkomen.elementen.item:
                        # 02.10 Voornamen
                        if element.nummer == 210:
                            voornamen = element.waarde or voornamen

                        # 02.30 Voorvoegsel geslachtsnaam
                        if element.nummer == 230:
                            infix = element.waarde or infix

                        # 02.40 Geslachtsnaam
                        if element.nummer == 240:
                            geslachtsnaam = element.waarde or geslachtsnaam

                        # 03.10 Geboortedatum
                        if element.nummer == 310:
                            geboortedatum = element.waarde or geboortedatum

                        # 04.10 Geslachtsaanduiding
                        if element.nummer == 410:
                            geslachtsaanduiding = element.waarde or geslachtsaanduiding

                # Categorie 05    Huwelijk/geregistreerd partnerschap
                if categorievoorkomen.categorienummer == 5:
                    partner_data = categorievoorkomen.elementen.item

                    # Get the marriage start date first
                    current_marriage_date = get_waarde_from_item(partner_data, 610)
                    if not current_marriage_date:
                        current_marriage_date = get_waarde_from_item(partner_data, 710)

                    # Get the current partner name
                    current_surname_partner = get_waarde_from_item(partner_data, 240)
                    current_infix_partner = get_waarde_from_item(partner_data, 230)

                    if designation_name.lower() == "e":
                        # designation_name == E means using 'eigen' / 'your own' surname
                        surname_partner = current_surname_partner
                        infix_partner = current_infix_partner
                    elif convert_to_int(marriage_date) < convert_to_int(
                        current_marriage_date
                    ):
                        # designation_name != E, using the most recent name from partner
                        marriage_date = current_marriage_date
                        surname_partner = current_surname_partner
                        infix_partner = current_infix_partner

                # Categorie 08    Verblijfplaats
                if categorievoorkomen.categorienummer == 8:
                    for element in categorievoorkomen.elementen.item:

                        # 1110          Straatnaam
                        if element.nummer == 1110:
                            street_name = element.waarde or street_name

                        # 1120          Huisnummer
                        if element.nummer == 1120:
                            house_number = element.waarde or house_number

                        # 1130          Huisletter
                        if element.nummer == 1130:
                            house_letter = element.waarde or house_letter

                        # 1140          Huisnummertoevoeging
                        if element.nummer == 1140:
                            house_number_additional = (
                                element.waarde or house_number_additional
                            )

                        # 1150          Aanduiding bij huisnummer
                        if element.nummer == 1150:
                            info_house_number = element.waarde or info_house_number

                        # 1160          Postcode
                        if element.nummer == 1160:
                            postcode = element.waarde or postcode

                        # 1170          Woonplaatsnaam
                        if element.nummer == 1170:
                            woonplaatsnaam = element.waarde or woonplaatsnaam

                        # 1210          Locatiebeschrijving
                        if element.nummer == 1210:
                            location_information = (
                                element.waarde or location_information
                            )

                        # 1310          Land adres buitenland
                        if element.nummer == 1310:
                            country_address_foreign = (
                                element.waarde or country_address_foreign
                            )

                        # 1330          Regel 1 adres buitenland
                        if element.nummer == 1330:
                            first_row_foreign_address = (
                                element.waarde or first_row_foreign_address
                            )

                        # 1340          Regel 2 adres buitenland
                        if element.nummer == 1340:
                            second_row_foreign_address = (
                                element.waarde or second_row_foreign_address
                            )

                        # 1350          Regel 3 adres buitenland
                        if element.nummer == 1350:
                            third_row_foreign_address = (
                                element.waarde or third_row_foreign_address
                            )

                        # 11.60 Postcode
                        if element.nummer == 1160:
                            postcode = element.waarde or postcode

                        # 11.70 Woonplaatsnaam
                        if element.nummer == 1170:
                            woonplaatsnaam = element.waarde or woonplaatsnaam

    return {
        # Categorie 01    Persoon
        "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=voornamen),
        "AanduidingNaamgebruik": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=designation_name
        ),
        "VoorvoegselGeslachtsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=infix
        ),
        "Geslachtsaanduiding": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=geslachtsaanduiding
        ),
        "Geslachtsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=geslachtsnaam
        ),
        "AdelijkeTitel": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=adel_titel
        ),
        "Geboortedatum": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=geboortedatum
        ),
        # Categorie 05    Huwelijk/geregistreerd partnerschap
        "GeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=surname_partner
        ),
        "VoorvoegselGeslachtsnaamPartner": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=infix_partner
        ),
        # Categorie 08    Verblijfplaats
        "Straatnaam": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=street_name),
        "Huisnummer": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=house_number),
        "Huisletter": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=house_letter),
        "Huisnummertoevoeging": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=house_number_additional
        ),
        "AanduidingBijHuisnummer": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=info_house_number
        ),
        "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=postcode),
        "Woonplaatsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=woonplaatsnaam
        ),
        "Locatiebeschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=location_information
        ),
        "LandAdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=country_address_foreign
        ),
        "Regel1AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=first_row_foreign_address
        ),
        "Regel2AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=second_row_foreign_address
        ),
        "Regel3AdresBuitenland": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=third_row_foreign_address
        ),
        # We have no permission to request gemeente van inschrijving from RVIG
        "GemeenteVanInschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=None
        ),
    }
