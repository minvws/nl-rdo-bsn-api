import psycopg2
from bsn_to_name.config import config


def connect(database_name=None, user=None, password=None):
    config_section = "DEFAULT"
    connection = psycopg2.connect(
        f"host={config[config_section]['db_host']} "
        f"port={config[config_section]['db_port']} "
        f"dbname={database_name or config[config_section]['db_name']} "
        f"user={user or config[config_section]['db_user']} "
        f"password={password or config[config_section]['db_pass']} "
    )
    connection.set_session(autocommit=True)
    return connection
