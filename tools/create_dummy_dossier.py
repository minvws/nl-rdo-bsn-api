import configparser as __configparser
import os
import nacl.hash
import nacl.utils
import nacl.secret
import nacl.public
import psycopg2
from nacl.encoding import Base64Encoder


def _read_config():
    """Read and set the config file data"""
    config = __configparser.ConfigParser()
    dir_path = os.path.dirname(os.path.realpath(__file__))
    config_file = os.path.join(os.path.dirname(dir_path), "monster.conf")
    if not os.path.exists(config_file):
        raise SystemError("Unable to locate monster.conf")

    with open(config_file) as config_file_object:
        config.read_file(config_file_object)

    return config


def connect(user=None, password=None):
    config = _read_config()
    connection = psycopg2.connect(
        f"host={config['DEFAULT']['db_host']} "
        f"port={config['DEFAULT']['db_port']} "
        f"dbname={config['DEFAULT']['db_name']} "
        f"user={user} "
        f"password={password} "
    )
    connection.set_session(autocommit=True)
    return connection


def create_test_dossier_entry(
    bsn_external, first_vaccination, second_vaccination, vaccine_name, lot_number, notes
):
    # nosec: using hardcoded super user to create entry in local dev tool
    connection = connect(user="postgres", password="postgres")  # nosec
    with connection.cursor() as cursor:
        columns = [
            "bsn_external",
            "first_vaccination",
            "second_vaccination",
            "vaccine_name",
            "lot_number",
            "notes",
        ]
        values = [
            bsn_external,
            first_vaccination,
            second_vaccination,
            vaccine_name,
            lot_number,
            notes,
        ]
        # fmt: off
        sql = (
                "INSERT INTO public.dossiers " # nosec test method
                "({}) VALUES ({})".format(
                    ", ".join(columns),
                    ', '.join(['%s'] * len(columns))
                )
            )
        # fmt: on
        cursor.execute(sql, values)


def create():
    initial_hash = "0000000121970-05-01Achternaam"
    test_config = {"dossier_static_salt": "aaaaaaaaaaaaaaaa"}
    bsn_external = nacl.hash.blake2b(
        initial_hash.encode(),
        salt=test_config["dossier_static_salt"].encode(),
        encoder=Base64Encoder,
    ).decode()

    # Make an existing test dossier
    create_test_dossier_entry(
        bsn_external,
        "2021-04-26",
        None,
        "COVID-19 VACCIN PFIZER INJVLST 0,3ML",
        "EJ6795",
        None,
    )
    print("Created new dummy dossier")
    print("BSN: 000000012 Date of birth: 01-05-1970")


create()
