import os
from time import sleep
from http import HTTPStatus
from typing import Any, Optional, Tuple
from flask import Flask, jsonify, request
from bsn_to_name.config import config
from bsn_to_name.services import request_name_from_bsn, decrypt_request, encrypt_request


class BsnToNameLookup(Flask):
    """Flask Application to return name details from BSN"""

    def is_valid_access_token(self, access_token) -> bool:
        """Checks if the access token from the request is valid"""

        if access_token == config["DEFAULT"]["access_token"]:
            return True

        # making brute force attacks just a bit harder and more noticeable for ops
        sleep(4)
        return False

    def _read_config(self, config_file):
        """Read and set the config file data"""

        with open(config_file) as config_file_object:
            config.read_file(config_file_object)

    def configure(self, test_config) -> None:
        """Configures the application and reads the config file, runs at startup"""

        # from bsn_to_name.config import config
        config_file = "/etc/monster.conf"
        dev_config_file = "monster.conf"
        if os.path.exists(config_file):
            self._read_config(config_file)
        else:
            self._read_config(dev_config_file)

        # Overwrite any default settings during test.
        if test_config:
            config["DEFAULT"]["access_token"] = test_config.get("access_token")

        self.validate_configured_access_token()

    def validate_configured_access_token(self) -> None:
        """Checks if the access token is valid, runs at startup"""

        token = config["DEFAULT"]["access_token"]

        if not token:
            raise SystemError("access_token is not defined empty. configure it.")

        if len(token) < 64:
            raise SystemError(
                f'access_token starting with "{token[0:10]}" is too short'
            )

        if len(token) > 255:
            raise SystemError(f'access_token starting with "{token[0:10]}" is too long')

        # Do not allow the use of example access tokens in production
        banned_tokens = [
            "client1-BRBA-demo_access_token_replace_me_with_one_or_more_token",
            "client2-BRBA-demo_huauds7uh20i-r921huapsoff-f0wqkpo2roihfdsh9813",
        ]
        if token in banned_tokens:
            raise ValueError(
                "Change the access token in the configuration, do not use example tokens."
            )

    def validate_request(self, request_data) -> Optional[Tuple[Any, int]]:
        """Validate the current request (access token), runs for every request"""

        if not self.is_valid_access_token(request_data.get("access_token", None)):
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


def create_app(test_config=None):
    app = BsnToNameLookup(__name__)
    app.configure(test_config)

    @app.route("/health/", methods=["GET"])
    def health_check():  # pylint: disable=unused-variable
        """
        This method does a basic health check for the application.
        It should return statuscode 200 or 400 if it encountered errors
        Note: Lookup to BSN api without 'fake data' setting
        (using the cert provided in the config file)
        """

        try:
            bsn_result = request_name_from_bsn("000000012", 2000, False)
        # pylint: disable=broad-except
        except Exception as error:
            return (
                jsonify(
                    {
                        "healthy": False,
                        "errors": ["Failed to get bsn_result: {}".format(error)],
                    }
                ),
                HTTPStatus.BAD_REQUEST,
            )

        if not bsn_result:
            return (
                jsonify({"healthy": False, "errors": ["Failed to get bsn_result"]}),
                HTTPStatus.BAD_REQUEST,
            )

        if not bsn_result.get("firstNames"):
            return (
                jsonify({"healthy": False, "errors": ["Failed to get bsn_result"]}),
                HTTPStatus.BAD_REQUEST,
            )

        return jsonify({"healthy": True, "errors": []}), HTTPStatus.OK

    @app.route("/", methods=["GET"])
    def verification_app_is_running():  # pylint: disable=unused-variable
        return jsonify({"message": "Lookup service is running"}), HTTPStatus.OK

    @app.route("/lookup", methods=["POST"])
    def lookup():  # pylint: disable=unused-variable
        request_data = request.get_json(force=True)

        # Validate access token
        if app.validate_request(request_data):
            # Add audit trail logging here
            return app.validate_request(request_data)

        # Unpack request data
        bsn = request_data.get("bsn")
        date_of_birth = request_data.get("date_of_birth")
        public_key = request_data.get("public_key")

        # Check if required fields are set
        if not bsn or not date_of_birth or not public_key:
            return (
                jsonify({"errors": ["Missing parameters in request"]}),
                HTTPStatus.BAD_REQUEST,
            )

        # Decrypt request_data using private key for this endpoint
        try:
            decrypted_data = decrypt_request(
                {"bsn": bsn, "date_of_birth": date_of_birth}
            )
        # pylint: disable=broad-except
        except:
            return (
                jsonify({"errors": ["Failed to decrypt data"]}),
                HTTPStatus.BAD_REQUEST,
            )

        # Get encrypted information for this bsn
        try:
            # Add audit trail logging here
            bsn_result = request_name_from_bsn(
                decrypted_data.get("bsn"),
                decrypted_data.get("date_of_birth"),
                config["DEFAULT"].get("use_fake_svbz_data", "").lower() == "true",
            )
        # pylint: disable=broad-except
        except:
            return (
                jsonify({"errors": ["Failed to lookup data"]}),
                HTTPStatus.BAD_REQUEST,
            )

        # Encrypt the result using provided public key from the frontend
        out = encrypt_request(bsn_result, public_key)
        if not out:
            return (
                jsonify({"errors": ["Failed to return results"]}),
                HTTPStatus.BAD_REQUEST,
            )

        # Return the encrypted data
        return jsonify({"data": out, "errors": []}), HTTPStatus.OK

    return app
