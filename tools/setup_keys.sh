echo "Don't run this in production: this will create a keypair (public & private key) for database audit logging, monster should only have access to the public key from DB"

if [ ! -d secrets ] ; then
  mkdir secrets
fi

echo "Make zkvi keypair"
php -r '$keypair = sodium_crypto_box_keypair(); file_put_contents("secrets/zkvi.pub", base64_encode(sodium_crypto_box_publickey($keypair))); file_put_contents("secrets/zkvi.priv", base64_encode(sodium_crypto_box_secretkey($keypair)));'
echo "Make audit db keys"
php -r '$keypair = sodium_crypto_box_keypair(); file_put_contents("secrets/audit_db_key.pub", base64_encode(sodium_crypto_box_publickey($keypair))); file_put_contents("secrets/audit_db_key.priv", base64_encode(sodium_crypto_box_secretkey($keypair)));'
echo "Make RSA signing key"
openssl genrsa -out secrets/private_unencrypted.pem 2048