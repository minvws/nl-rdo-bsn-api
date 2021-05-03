import psycopg2
from bsn_to_name.config import config


def connect(database_name=None, user=None, password=None):
    config_section = "DEFAULT"
    connection_string = (
        f"host={config[config_section]['db_host']} "
        f"port={config[config_section]['db_port']} "
        f"dbname={database_name or config[config_section]['db_name']} "
        f"user={user or config[config_section]['db_user']} "
        f"password={password or config[config_section]['db_pass']} "
    )
    if config[config_section]["db_ssl_mode"] not in ["disable", "", None]:
        connection_string += (
            f"sslmode={config[config_section]['db_ssl_mode']} "
            f"sslrootcert={config[config_section]['db_ssl_rootcert']} "
            f"sslcert={config[config_section]['db_ssl_cert']} "
            f"sslkey={config[config_section]['db_ssl_key']} "
        )

    connection = psycopg2.connect(connection_string)
    connection.set_session(autocommit=True)
    return connection
