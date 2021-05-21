# Monster

Service to retrieve name details from BSN (Burger Service Nummer). This endpoint is currently being used by ZKVI / harrie-3.

# Setup

Monster requires a keypair. The public key can be shared with harrie-3 (see: ZKVI_PUBKEY_CLIENT / (repo)[https://github.com/91divoc-ln/harrie-3/blob/develop/config/crypto.php#L18])
This public key will be sent along the request to ensure end to end encryption.

# Encryption

The fields that are part of the request payload must be encrypted:

Current usecase in harrie-3:

1. harrie-3 frontend uses the ZKVI_PUBKEY_CLIENT to encrypt the fields and makes a new keypair in the browser.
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

You can run make keys-dev to set these up. Only do this during development.

# Usage

Main post request can be made to /lookup:

required fields:

1. bsn = must be encrypted using public key from monster
2. date_of_birth = must be encrypted using public key from monster
3. public_key = Hex encoded public key used to encrypt the results
4. user_email = User email from harrie-3, used to create audit trails

# Development

Copy the monster.conf.example file

Fill in the database settings 
Database connection is used to write encrypted audit trails.

DB_HOST=localhost

DB_PORT=5433

DB_NAME=backend_db

DB_USER=monster

DB_PASS=monster

# Start

To run monster:

development: 

`make run`

production:

`make run-prod`
