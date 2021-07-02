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
                    # 02.10 Voornamen
                    10210,
                    # 02.30 Voorvoegsel geslachtsnaam
                    10230,
                    # 02.40 Geslachtsnaam
                    10240,
                    # 03.10 Geboortedatum
                    10310,
                    # 11.70 Woonplaatsnaam
                    11170,
                    # 11.60 Postcode
                    11160,
                    # 09.10 Gemeente van inschrijving
                    10910,
                    # Adelijke titel
                    10220,
                    # Geslachtsaanduiding
                    10410,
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
    gemeentevaninschrijving = ""
    infix = ""
    for persoonslijst in result.vraagReturn.persoonslijsten.item:
        for categoriestapel in persoonslijst.categoriestapels.item:
            for categorievoorkomen in categoriestapel.categorievoorkomens.item:
                if categorievoorkomen.categorienummer != 1:
                    continue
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

                    # 11.60 Postcode
                    if element.nummer == 1160:
                        postcode = element.waarde or postcode

                    # 11.70 Woonplaatsnaam
                    if element.nummer == 1170:
                        woonplaatsnaam = element.waarde or woonplaatsnaam

                    # 09.10 Gemeente van inschrijving
                    if element.nummer == 910:
                        gemeentevaninschrijving = (
                            element.waarde or gemeentevaninschrijving
                        )

                    # 04.10 Geslachtsaanduiding
                    if element.nummer == 410:
                        geslachtsaanduiding = element.waarde or geslachtsaanduiding

                    # 02.20 Adelijke titel
                    if element.nummer == 220:
                        adel_titel = element.waarde or adel_titel

    return {
        "Voornamen": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=voornamen),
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
        "Postcode": Resultaat(Opgegeven=None, Afwijkend=None, Werkelijk=postcode),
        "Woonplaatsnaam": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=woonplaatsnaam
        ),
        "GemeenteVanInschrijving": Resultaat(
            Opgegeven=None, Afwijkend=None, Werkelijk=gemeentevaninschrijving
        ),
    }
