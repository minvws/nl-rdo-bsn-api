import psycopg2

# Skip Redis when not enabled
try:
    import redis
except Exception as error:  # pylint: disable=broad-except
    print("Skipping Redis import")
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


def redis_connect():
    if config["REDIS"]["SSL_ENABLED"] not in ["disable", "", None]:
        return redis.StrictRedis(
            decode_responses=True,
            host=config["REDIS"]["HOST"],
            port=config["REDIS"]["PORT"],
            ssl=config["REDIS"]["SSL_ENABLED"],
            ssl_keyfile=config["REDIS"]["SSL_KEYFILE"],
            ssl_certfile=config["REDIS"]["SSL_CERTFILE"],
            ssl_cert_reqs=config["REDIS"]["SSL_CERT_REQS"],
            ssl_ca_certs=config["REDIS"]["SSL_CA_CERTS"],
        )

    return redis.Redis(host=config["REDIS"]["HOST"], port=config["REDIS"]["PORT"])
