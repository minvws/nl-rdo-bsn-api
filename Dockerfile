FROM python:3.8-slim-buster
WORKDIR /app

RUN apt-get update \
    && apt-get install -y gcc libpq-dev gnutls-bin softhsm2 libsofthsm2 libengine-pkcs11-openssl make python3-virtualenv

COPY requirements.txt requirements.txt
RUN pip3 install -r requirements.txt

COPY ./ /app
COPY monster.conf.docker monster.conf

RUN ["ls", "/app", "-lah"]


RUN ["make", "clean"]
RUN ["make", "venv"]

CMD ["make", "run"]
