import os
import argparse
from bsn_to_name.config import config
from bsn_to_name.rvig import rvig


def _read_config(config_file):
    """Read and set the config file data"""

    # pylint: disable=unspecified-encoding
    with open(config_file) as config_file_object:
        config.read_file(config_file_object)


def main():
    config_file = "/etc/monster.conf"
    dev_config_file = "monster.conf"
    if os.path.exists(config_file):
        _read_config(config_file)
    else:
        _read_config(dev_config_file)

    parser = argparse.ArgumentParser(
        description="Execute RVIG request to change password."
    )
    parser.add_argument("new_password", type=str, help="New RVIG password")
    args = parser.parse_args()

    # put the new password here
    new_password = args.new_password
    if not new_password:
        print("No password given!")
        return

    result = rvig.change_rvig_password(new_password)
    print(result)


if __name__ == "__main__":
    main()
