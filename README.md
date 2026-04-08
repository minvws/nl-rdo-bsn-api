# Monster

Monster is a service that can be used to retrieve name details using a BSN (Burger Service Nummer). 

Possible use cases are: 
1. Validating BSN in registration forms. (e.g. the postal code or date of birth will be submitted as well and compared agains the result )
2. Retrieving information about a person (e.g. to create letters addressed to this person)

This endpoint is currently being used by: 
- harrie-3 in ZKVI mode to directly validate entered BSNs.
- inge-3 (hkvi) to validate entered BSNs and to create letters with address information and to request inge-4 access tokens that are used to fetch events from vaccination providers (RIVM, GGD etc).

Monster uses SBV-Z (Sectorale Berichtenvoorziening in de Zorg) or RVIG (Rijksdienst voor Identiteitsgegevens) to lookup personal data using BSN number.

# Quick start for development (based on default values in example.conf)

0. For docker see instructions see: [inge-0](https://github.com/91divoc-ln/inge-0)

1. Copy monster.conf.example file and rename to monster.conf

2. Set the correct APP_MODE based on your usecase:
ZKVI: Stored dossiers will be added to the bsn result

3. Set the correct BSN_SERVICE based on your usecase:
SBVZ / RVIG

4. Set the `ACCESS_TOKEN`, it must be between 64 and 255 characters long.

5. Create the `BSN_LOOKUP_KEY` ec key. You can use the /tools/setup_keys.sh (make keys-dev)
This key is used to decrypt the incoming request (Give monster the public key and your other application the private key)

6. Create the `AUDIT_DB_KEY`. You can use the /tools/setup_keys.sh (make keys-dev).
Public key to encrypt audit trails in the provided database in the audit_trails table.

7. Create the `DOSSIER_DB_KEY`.
Private key to decrypt dossier data from backend_db database, monster needs to return information from additional dossiers

8. Set database settings:
Monster uses a database for the following reasons:
- To write audit trails (see [here](https://github.com/91divoc-ln/documentatie/wiki/Beleid-Verslaglegging-en-monitoren) for full spec)
- To search for personal medical dossiers (in ZKVI mode)

```
DB_HOST=localhost
DB_PORT=5433
DB_NAME=backend_db
DB_USER=monster
DB_PASS=monster
```

9. Enable / Disable JWT mode

If you don't need inge-4 access tokens set `[JWT] ENABLED` to false

10. (only when JWT tokens are enabled) Set database settings for Redis
```
[REDIS]
# Redis database will be used to store encrypted access_token + BSN 
HOST=127.0.0.9
PORT=6379
SSL_ENABLED=disable
```

11. Run monster: `make run`

# More information about Monster.conf

- `ACCESS_TOKEN`: The value must exactly match the incoming request, good practice is to remove quotes (")

- `REDIS_BSN_SYMM_KEY`: This is not a path to file, but a hex encoded key value. This value must match the Redis key in inge-6.

- `ALLOW_YEAR_FORMAT`: It is also possible to support only the year for the provided date of birth. Set this to True.

- `DOSSIER_STATIC_SALT`: This salt is used to create the bsn_external hash for audit trails. 
The hash is created from: (bsn + second_hash_element(dob or postal code) + surname) + DOSSIER_STATIC_SALT

- `USE_FAKE_SBVZ_DATA`: Development only: Allows to return fake data and skip talking to the actual BSN apis. (You can find the fake data set: bsn_to_name/fake_data.py). Note: This data is also validated against the fake set. That means that you will have enter a valid postcode or date of birth combination with the BSN. 
When fake SBVZ data has been enabled any BSN will pass, but only with the following DOB or Postal code: 1970-05-01, 1234AB / 1234

# Encryption

The fields that are part of the request payload must be encrypted:

Current usecase in harrie-3:

1. harrie-3 frontend uses the `ZKVI_PUBKEY_CLIENT` to encrypt the fields and makes a new keypair in the browser.
The frontend will send the new created keypair along with the request.

2. harrie-3 backend / proxy makes a secure connection to Monster (through Apache server)

3. Monster checks if all the fields are set

4. Monster decrypts the fields using it's own private key (see: BSN_LOOKUP_KEY in monster.conf.example)

5. Monster does the BSN lookup using SBVZ / WDL api.

6. Monster encrypts the result using the provided public key from the frontend.

7. Frontend decrypts the results.

For audit trails: Monster can only encrypt the data using a database public key.
This must be set: see `AUDIT_DB_KEY` in monster.conf.example
Default location is `secrets/audit_db_key.pub`.

Redis DB encryption:

See `services.encrypt_bsn_for_jwt_token()` there Monster encrypts the plaintext BSN for storage in the Redis DB.
The BSN will be encrypted using SecretBox encryption using the HexEncoded REDIS_BSN_SYMM_KEY. 

JWT siging key:
The JWT token will be signed using the provided RSA_SIGNING_KEY

You can run make keys-dev to set these up. Only do this during development.

# Usage

Main post request can be made to /lookup:

required fields:

1. `bsn`: Encrypted using public key from: `BSN_LOOKUP_KEY`

2. `date_of_birth`: Encrypted using public key from: `BSN_LOOKUP_KEY`: must be `YYYY-MM-DD` or `YYYYMMDD` or only `YYYY` (when the `ALLOW_YEAR_FORMAT` has been enabled)

3. (or `postal_code` (Instead of `date_of_birth`): Encrypted using public key from: `BSN_LOOKUP_KEY`. can be only digits or with numbers: `0000AA` or `0000`)

3. `public_key`: Hex encoded public key used to encrypt the results on the way back.

4. `user_email`: Used for audit trails, must be provided but not encrypted

5. `user_name`: Used for audit trails, must be provided but not encrypted

6. `user_role_text`: e.g. 'admin'. Used for audit trails, must be provided but not encrypted.

7. `organisation`: e.g. 'Naam Ziekenhuis'. Used for audit trails, must be provided but not encrypted.

8. `admin_email`: Email from the administrator in charge of the current user. Used for audit trails, must be provided but not encrypted.

9. `admin_name`: Name from the administrator in charge of the current user. Used for audit trails, must be provided but not encrypted.

# Exceptions

Monster can throw the following http return codes:

- 422: (HttpUnprocessableEntity): When not all required fields have been provided or when Monster fails to decrypt the request.
- 403: (HttpNotAuthorized): When the ACCESS_TOKEN does not match the incoming access_token.
- 404: (HttpNotFound): When the provided BSN has not been found when requesting the BSN.
- 400: (HttpBadRequest): When the provided BSN does not match with the provided postal code or date of birth.
- 500: (HttpInternalServerError): Something is wrong or a config value is missing.

# Information from Monster

When RVIG was used to request information the following information will be returned:

```
{
    "firstNames": "Naomi",
    "surname": "Goede",
    "prefixSurname": "van het",
    "location": "Amsterdam",
    "gender": "V",
    "honorary_title": "",
    "postal_code": "1234AB",
    "infix_partner": "van",
    "designation_name": "E",
    "surname_partner": "Peters",
    "street_name": "Banenenweg",
    "house_number": "66",
    "house_letter": "A",
    "house_number_additional": "B",
    "info_house_number": "by",
    "location_information": "Middelste gebouw",
    "country_address_foreign": "Duitsland",
    "first_row_foreign_address": "Pariser Platz",
    "second_row_foreign_address": "10117 Berlin",
    "third_row_foreign_address": "Platz",
    "date_of_birth": "19700501",
    "jwt": "encoded-jwt-token" // when enabled using [JWT] ENABLED = True
}
```

When SBVZ was used:

```
{
    "firstNames": "Test-first-name",
    "surname": "Test-surname",
    "prefixSurname": "Test-prefix-surname",
    "location": "Den Haag",
    "date_of_birth": "19700102",
    "postal_code": "1234AB",
    "jwt": "encoded-jwt-token" // when enabled using [JWT] ENABLED = True
}
```

# Misc

RVIG: We currently don't have permission to request 'GemeenteVanInschrijving' (Location: Monster will use 'WoonplaatsNaam' instead) and 'AdelijkeTitel' (honorary_title), these values will always return an empty string.

SBVZ: Currently does not return address information.

SBVZ/ZKVI: To create dummy dossiers for testing: `make create-dossier` or tools/create_dummy_dossier.py

# Health endpoint

Go to /health

You can set the to be tested BSN using `HEALTH_BSN` and `HEALTH_DATE_OF_BIRTH`
Note: The health endpoint always ignores the `USE_FAKE_SBVZ_DATA` setting

# Tests

Monster is using Pytest, run the suite using: `make test`
Mocked data for RVIG can be found here: tests\rvig\999995571.xml
This is only used for the test_rvig.py tests. The other tests use: bsn_to_name\fake_data.py

## Licensing

This repository follows the [REUSE Specfication v3.2](https://reuse.software/spec-3.2/). The code is available under the
EUPL-1.2 license, but the fonts and images are not. Please see [LICENSES/](./LICENSES), [REUSE.toml](./REUSE.toml) and
the individual `*.license` files (if any) for copyright and license information.
