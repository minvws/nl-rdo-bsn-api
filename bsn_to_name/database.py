import psycopg2
from bsn_to_name.config import config


def connect(database_name=None, user=None, password=None):
    config_section = "DEFAULT"
    connection_string = (
        f"host={config[config_section]['DB_HOST']} "
        f"port={config[config_section]['DB_PORT']} "
        f"dbname={database_name or config[config_section]['DB_NAME']} "
        f"user={user or config[config_section]['DB_USER']} "
        f"password={password or config[config_section]['DB_PASS']} "
    )
    if config[config_section]["DB_SSL_MODE"] not in ["disable", "", None]:
        connection_string += (
            f"sslmode={config[config_section]['DB_SSL_MODE']} "
            f"sslrootcert={config[config_section]['DB_SSL_ROOTCERT']} "
            f"sslcert={config[config_section]['DB_SSL_CERT']} "
            f"sslkey={config[config_section]['DB_SSL_KEY']} "
        )

    connection = psycopg2.connect(connection_string)
    connection.set_session(autocommit=True)
    return connection
