import copy
import logging
import os
from time import sleep
from http import HTTPStatus
from typing import Any, Optional, Tuple
from flask import Flask, jsonify, request
from bsn_to_name.config import config
from bsn_to_name import database, exceptions
from bsn_to_name import services


def is_valid_access_token(access_token) -> bool:
    """Checks if the access token from the request is valid"""

    if access_token == config["DEFAULT"]["ACCESS_TOKEN"]:
        return True

    # making brute force attacks just a bit harder and more noticeable for ops
    sleep(4)
    return False


def _read_config(config_file):
    """Read and set the config file data"""

    # pylint: disable=unspecified-encoding
    with open(config_file) as config_file_object:
        config.read_file(config_file_object)


def configure(test_config) -> None:
    """Configures the application and reads the config file, runs at startup"""

    logger = logging.getLogger(__name__)

    # from bsn_to_name.config import config
    config_file = "/etc/monster.conf"
    dev_config_file = "monster.conf"
    if os.path.exists(config_file):
        _read_config(config_file)
    else:
        _read_config(dev_config_file)

    # Overwrite any default settings during test.
    if test_config:
        config["DEFAULT"]["ACCESS_TOKEN"] = test_config.get("access_token")
        if "db_name" in test_config:
            config["DEFAULT"]["db_name"] = test_config.get("db_name")
        if "dossier_static_salt" in test_config:
            config["DEFAULT"]["dossier_static_salt"] = test_config.get(
                "dossier_static_salt"
            )

    validate_configured_access_token()
    validate_database_connection()

    if not config["DEFAULT"].get("APP_MODE"):
        # App mode not defined, defaulting to ZKVI
        config["DEFAULT"]["APP_MODE"] = "ZKVI"
        logger.warning("[DEFAULT][APP_MODE] not defined, defaulting to ZKVI")
        logger.warning("Monster will use SBVZ and attempt to look for dossiers")

    if not os.path.exists(config["DEFAULT"]["BSN_LOOKUP_KEY"]):
        raise SystemError("BSN_LOOKUP_KEY is not defined. configure it.")

    if config["DEFAULT"]["APP_MODE"].lower() == "zkvi":
        if not os.path.exists(config["DEFAULT"]["DOSSIER_DB_KEY"]):
            raise SystemError("DOSSIER_DB_KEY is not defined. configure it.")

        if not config["DEFAULT"].get("dossier_static_salt"):
            raise SystemError("dossier_static_salt is not defined in monster.conf!")

        # Check if dossier static salt is configured correctly
        if len(config["DEFAULT"]["dossier_static_salt"]) > 16:
            raise SystemError("dossier_static_salt must be no longer than 16 bytes!")

    if not config["DEFAULT"].get("BSN_SERVICE"):
        raise SystemError("BSN_SERVICE should be set to SBVZ or RVIG")

    if config["DEFAULT"]["BSN_SERVICE"].upper() == "SBVZ":
        logger.warning("Monster will use SBVZ")
    elif config["DEFAULT"]["BSN_SERVICE"].upper() == "RVIG":
        logger.warning("Monster will use RVIG")
    else:
        raise SystemError("BSN_SERVICE should be set to SBVZ or RVIG")

    if config["DEFAULT"]["APP_MODE"].lower() == "zkvi":
        logger.warning("Monster will attempt to look for dossiers")

    if "ENABLED" in config["JWT"] and config["JWT"]["ENABLED"].lower() == "true":
        logger.warning("JWT mode is enabled")

    if os.getenv("UNIT_TEST_JWT_SUB"):
        logger.warning("UNIT_TEST_JWT_SUB HAS BEEN ENABLED. AT_HASH IS NOT UNIQUE")
        logger.warning("DO NOT USE THIS MODE IN PRODUCTION!")


def validate_database_connection() -> None:
    connection = database.connect()
    if not connection:
        raise SystemError("failed to connect to database")

    connection.close()


def validate_configured_access_token() -> None:
    """Checks if the access token is valid, runs at startup"""

    token = config["DEFAULT"]["ACCESS_TOKEN"]

    if not token:
        raise SystemError("ACCESS_TOKEN is not defined empty. configure it.")

    if len(token) < 64:
        raise SystemError(f'ACCESS_TOKEN starting with "{token[0:10]}" is too short')

    if len(token) > 255:
        raise SystemError(f'ACCESS_TOKEN starting with "{token[0:10]}" is too long')

    # Do not allow the use of example access tokens in production
    banned_tokens = [
        "client1-BRBA-demo_access_token_replace_me_with_one_or_more_token",
        "client2-BRBA-demo_huauds7uh20i-r921huapsoff-f0wqkpo2roihfdsh9813",
    ]
    if token in banned_tokens:
        raise ValueError(
            "Change the access token in the configuration, do not use example tokens."
        )


def validate_request(request_data) -> Optional[Tuple[Any, int]]:
    """Validate the current request (access token), runs for every request"""

    if not is_valid_access_token(request_data.get("access_token", None)):
        return (
            jsonify({"errors": ["Access token missing or undefined."]}),
            HTTPStatus.UNAUTHORIZED,
        )

    if not request_data:
        return (
            jsonify({"errors": ["Missing parameters in request"]}),
            HTTPStatus.BAD_REQUEST,
        )

    return None


def redacted_log(data):
    if config["DEFAULT"].getboolean("LOG_PII", False):
        return data

    return "<pii_redacted>"


def create_app(test_config=None):  # pylint: disable=too-many-statements
    config_section = "DEFAULT"

    app = Flask(__name__)
    configure(test_config)
    logging.basicConfig(
        filename=config[config_section].get("LOGFILE", "monster.log"),
        format=config[config_section].get("LOGFORMAT"),
    )
    logger = logging.getLogger(__name__)
    logger.setLevel(config[config_section].get("LOGLEVEL", logging.WARNING))

    @app.route("/health/", methods=["GET"])
    def health_check():  # pylint: disable=unused-variable
        """
        This method does a basic health check for the application.
        It should return statuscode 200 or 400 if it encountered errors
        Note: Lookup to BSN api without 'fake data' setting
        (using the cert provided in the config file)
        """
        json_response = {"healthy": False}
        try:
            fake_sbvz = (
                config[config_section].get("USE_FAKE_SBVZ_DATA", "").lower() == "true"
            )
            health_bsn = config[config_section].get("HEALTH_BSN", "999990007")
            health_date_of_birth = config[config_section].get(
                "HEALTH_DATE_OF_BIRTH", "19500102"
            )
            bsn_result = services.request_name_from_bsn(
                health_bsn, health_date_of_birth, None, fake_sbvz
            )
            if fake_sbvz:
                json_response["FAKE_SBVZ"] = True

            # pylint: disable=broad-except
        except Exception as error:
            json_response["errors"] = [f"Failed to get bsn_result: {error}"]
            return jsonify(json_response), HTTPStatus.BAD_REQUEST
        if not bsn_result:
            json_response["errors"] = ["Failed to get bsn_result"]
            return jsonify(json_response), HTTPStatus.BAD_REQUEST
        if not bsn_result.get("firstNames"):
            json_response["errors"] = ["Failed to get bsn_result"]
            return jsonify(json_response), HTTPStatus.BAD_REQUEST
        json_response["healthy"] = True
        json_response["errors"] = []

        return jsonify(json_response), HTTPStatus.OK

    @app.route("/", methods=["GET"])
    def verification_app_is_running():  # pylint: disable=unused-variable
        return jsonify({"message": "Lookup service is running"}), HTTPStatus.OK

    @app.route("/lookup", methods=["POST"])
    def lookup():  # pylint: disable=unused-variable
        # pylint: disable=too-many-branches
        # pylint: disable=too-many-locals
        request_data = request.get_json(force=True)

        # Unpack request data
        bsn = request_data.get("bsn")
        date_of_birth = request_data.get("date_of_birth")
        postal_code = request_data.get("postal_code")
        public_key = request_data.get("public_key")
        user_email = request_data.get("user_email")
        user_name = request_data.get("user_name")
        user_role = request_data.get("user_role")
        organisation = request_data.get("organisation")
        admin_email = request_data.get("admin_email")
        admin_name = request_data.get("admin_name")
        fields = {
            "bsn": bsn,
            "public_key": public_key,
            "user_email": user_email,
            "user_name": user_name,
            "user_role_text": user_role,
            "organisation": organisation,
            "admin_email": admin_email,
            "admin_name": admin_name,
        }

        # Safe to log to syslog, bsn request will be logged to audit DB
        bsnsvc = config["DEFAULT"].get("BSN_SERVICE")
        env = os.environ.get("FLASK_ENV")
        request_log = {
            "user_email": user_email,
            "user_name": user_name,
            "user_role": "05",
            "user_role_text": user_role,
            "organisation": organisation,
            "admin_email": admin_email,
            "admin_name": admin_name,
            "activity_code": f"[oid],Monster,010001,'Inzage bsn bij {bsnsvc}'",
            "authorization": "uzi-pas/client-cert/access_token",
            "consent_profile": "Geen bijzonderheden",
            "access_control": "TTTF",
            "source": f"{env}/{bsnsvc.lower()}",
            "relation": "onbekend",
        }

        # Create data for database audit trail logging
        request_database_trail = copy.deepcopy(request_log)

        # Check if required fields are set
        for field in fields:
            if not fields[field]:
                logger.info(
                    "Incomplete request attemped, missing field: %s  User info: %s",
                    field,
                    redacted_log(request_log),
                )
                return (
                    jsonify({"errors": ["Missing parameters in request"]}),
                    HTTPStatus.UNPROCESSABLE_ENTITY,
                )

        if not postal_code and not date_of_birth:
            logger.info(
                "Incomplete request attemped, "
                "missing date_of_birth or postal_code. User info: %s",
                redacted_log(request_log),
            )
            return (
                jsonify({"errors": ["Missing parameters in request"]}),
                HTTPStatus.UNPROCESSABLE_ENTITY,
            )

        # Decrypt request_data using private key for this endpoint
        try:
            decrypted_data = services.decrypt_request(
                {"bsn": bsn, "date_of_birth": date_of_birth, "postal_code": postal_code}
            )
        # pylint: disable=broad-except
        except Exception as error:
            logger.warning("Failed to decrypt data %s", error)
            return (
                jsonify({"errors": ["Failed to decrypt data"]}),
                HTTPStatus.UNPROCESSABLE_ENTITY,
            )

        # Overwrite audit db information with decrypted results
        request_database_trail["bsn"] = decrypted_data.get("bsn")
        if decrypted_data.get("postal_code"):
            request_database_trail["postal_code"] = decrypted_data.get("postal_code")

        if decrypted_data.get("date_of_birth"):
            request_database_trail["date_of_birth"] = decrypted_data.get(
                "date_of_birth"
            )

        # Validate access token
        if validate_request(request_data):
            logger.info(
                "UNAUTHORIZED request. READ. User info: %s", redacted_log(request_log)
            )
            services.create_audit_trail(
                "UNAUTHORIZED request made", request_database_trail, "READ", False
            )
            return validate_request(request_data)

        logger.info(
            "attemped to request information. READ. User info: %s",
            redacted_log(request_log),
        )
        services.create_audit_trail(
            "User attemped to request information", request_database_trail, "READ", True
        )

        # Get encrypted information for this bsn
        try:
            bsn_result = services.request_name_from_bsn(
                decrypted_data.get("bsn"),
                decrypted_data.get("date_of_birth"),
                decrypted_data.get("postal_code"),
                config["DEFAULT"].get("USE_FAKE_SBVZ_DATA", "").lower() == "true",
            )
        except exceptions.BsnNoMatchWithBirthDate as error:
            logger.warning("Failed to match bsn with birth date %s", error)
            return (
                jsonify({"errors": ["Failed to match bsn with birth date"]}),
                HTTPStatus.BAD_REQUEST,
            )
        except exceptions.BsnNoMatchWithPostalCode as error:
            logger.warning("Failed to match bsn with postal code %s", error)
            return (
                jsonify({"errors": ["Failed to match bsn with postal code"]}),
                HTTPStatus.BAD_REQUEST,
            )
        except exceptions.BsnNotFoundException as error:
            logger.warning("BSN does not exists %s", error)
            return (
                jsonify({"errors": ["BSN does not exists"]}),
                HTTPStatus.NOT_FOUND,
            )
        except exceptions.BsnFormat as error:
            logger.warning("Incorrect bsn format %s", error)
            return (
                jsonify({"errors": ["BSN does not match format"]}),
                HTTPStatus.BAD_REQUEST,
            )
        except Exception as error:  # pylint: disable=broad-except
            logger.warning("Server error %s", error)
            return (
                jsonify({"errors": ["Server error"]}),
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

        # Do additional lookup of dossier information
        # using hash from bsn and date_of_birth / postal_code
        # This will allow the user from harrie-3 to view the vaccination history
        # from the person receiving the vaccination
        bsn_external = services.create_bsn_external(
            decrypted_data.get("bsn"),
            decrypted_data.get("date_of_birth") or decrypted_data.get("postal_code"),
            bsn_result.get("surname"),
        )
        bsn_result["bsn_external"] = bsn_external

        # future note: Test if this properly works with ZKVI
        if config["DEFAULT"]["APP_MODE"].lower() == "zkvi":
            try:
                dossiers = services.request_dossiers_from_bsn(bsn_external)
            # pylint: disable=broad-except
            except Exception as error:
                logger.warning("Failed to fetch dossiers %s", error)
                return (
                    jsonify({"errors": ["Failed to fetch dossiers"]}),
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                )

            bsn_result["dossiers"] = dossiers
            if dossiers:
                for dossier in dossiers:  # pylint: disable=unused-variable
                    logger.info(
                        "exported dossier: READ identityhash: %s User info: %s",
                        redacted_log(bsn_external),
                        redacted_log(request_log),
                    )
                    services.create_audit_trail(
                        "exported dossier",
                        request_database_trail,
                        "READ",
                        True,
                        bsn_external,
                    )

        # Generate JWT token to access inge-4
        if "ENABLED" in config["JWT"] and config["JWT"]["ENABLED"].lower() == "true":
            try:
                jwt = services.generate_jwt_token_from_bsn(decrypted_data.get("bsn"))
            # pylint: disable=broad-except
            except Exception as error:
                logger.warning("Failed to create JWT token %s", error)
                return (
                    jsonify({"errors": ["Failed to create JWT token"]}),
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                )

            bsn_result["jwt"] = jwt

        # Encrypt the result using provided public key from the frontend
        out = services.encrypt_request(bsn_result, public_key)
        if not out:
            logger.warning("Failed to return results")
            return (
                jsonify({"errors": ["Failed to return results"]}),
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

        # create a new audit trail
        logger.info(
            "Sucessfully exported information. READ User info: %s",
            redacted_log(request_log),
        )
        services.create_audit_trail(
            "Successfully exported information",
            request_database_trail,
            "READ",
            True,
            bsn_external,
        )

        # Return the encrypted data
        return jsonify({"data": out, "errors": []}), HTTPStatus.OK

    return app
