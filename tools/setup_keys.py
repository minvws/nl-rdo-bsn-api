import os

from nacl.public import PrivateKey
from nacl.encoding import Base64Encoder

print(
    "\n!!! Don't run this in production: this will create a keypair (public & private key) for database audit logging, monster should only have access to the public key from DB !!!\n"
)

if not os.path.exists("secrets"):
    os.makedirs("secrets")

for key_name in ["zkvi", "audit_db_key", "dossier_db_key", "redis_bsn_key"]:
    private_key = PrivateKey.generate()
    with open("secrets/{}.priv".format(key_name), "w") as priv_file:
        priv_file.write(private_key.encode(encoder=Base64Encoder).decode("utf-8"))
    with open("secrets/{}.pub".format(key_name), "w") as pub_file:
        pub_file.write(
            private_key.public_key.encode(encoder=Base64Encoder).decode("utf-8")
        )
