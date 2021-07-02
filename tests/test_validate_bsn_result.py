import pytest

from bsn_to_name import config, exceptions, services


def test_validate_bsn_result_rvig(caplog, fake_rvig_data):

    # Should return valid results
    result = services.validate_bsn_result(fake_rvig_data, "1987-04-01", None)
    assert result == {
        "firstNames": "Naomi",
        "surname": "Goede",
        "prefixSurname": "van het",
        "location": "Amsterdam",
        "gender": "V",
        "honorary_title": "PS",
    }


def test_validate_bsn_result_rvig_no_hon_title(caplog, fake_rvig_data_no_hon_title):

    # Should return valid results
    result = services.validate_bsn_result(
        fake_rvig_data_no_hon_title, "1987-04-01", None
    )
    assert result == {
        "firstNames": "Naomi",
        "surname": "Goede",
        "prefixSurname": "van het",
        "location": "Amsterdam",
        "gender": "V",
        "honorary_title": "",
    }


def test_validate_bsn_result(caplog, fake_sbvz_data):
    config.config["DEFAULT"]["ALLOW_YEAR_FORMAT"] = "False"

    # Entering full date of birth and comparing with result
    # Should return valid results
    result = services.validate_bsn_result(fake_sbvz_data, "1970-01-02", None)
    assert result == {
        "firstNames": "Test-first-name",
        "surname": "Test-surname",
        "prefixSurname": "Test-prefix-surname",
        "location": "Den Haag",
    }


def test_validate_bsn_result_postal_code_full(caplog, fake_sbvz_data):
    # Should return valid results
    result = services.validate_bsn_result(fake_sbvz_data, None, "1234AB")
    assert result == {
        "firstNames": "Test-first-name",
        "surname": "Test-surname",
        "prefixSurname": "Test-prefix-surname",
        "location": "Den Haag",
    }


def test_validate_bsn_result_postal_code_full_incorrect(caplog, fake_sbvz_data):
    with pytest.raises(exceptions.BsnNoMatchWithPostalCode):
        services.validate_bsn_result(fake_sbvz_data, None, "9999AB")


def test_validate_bsn_result_postal_code_incorrect(caplog, fake_sbvz_data):
    with pytest.raises(exceptions.BsnNoMatchWithPostalCode):
        services.validate_bsn_result(fake_sbvz_data, None, "9999")


def test_validate_bsn_result_postal_code_only_digits(caplog, fake_sbvz_data):
    # Should return valid results
    result = services.validate_bsn_result(fake_sbvz_data, None, "1234")
    assert result == {
        "firstNames": "Test-first-name",
        "surname": "Test-surname",
        "prefixSurname": "Test-prefix-surname",
        "location": "Den Haag",
    }


def test_validate_bsn_result_with_year_enabled(caplog, fake_sbvz_data):
    config.config["DEFAULT"]["ALLOW_YEAR_FORMAT"] = "True"

    # Entering full date of birth and comparing with result
    # Should return valid results (Regardless of ALLOW_YEAR_FORMAT config value)
    result = services.validate_bsn_result(fake_sbvz_data, "1970-01-02", None)
    assert result == {
        "firstNames": "Test-first-name",
        "surname": "Test-surname",
        "prefixSurname": "Test-prefix-surname",
        "location": "Den Haag",
    }


def test_validate_bsn_result_with_year(caplog, fake_sbvz_data):
    config.config["DEFAULT"]["ALLOW_YEAR_FORMAT"] = "True"

    # Entering only the year and comparing with result
    # Should return valid results (Using ALLOW_YEAR_FORMAT config value)
    result = services.validate_bsn_result(fake_sbvz_data, "1970", None)
    assert result == {
        "firstNames": "Test-first-name",
        "surname": "Test-surname",
        "prefixSurname": "Test-prefix-surname",
        "location": "Den Haag",
    }


def test_validate_bsn_result_with_year_no_config_enabled(caplog, fake_sbvz_data):
    config.config["DEFAULT"]["ALLOW_YEAR_FORMAT"] = "False"

    # Entering only the year and comparing with result
    # Should raise exception (ALLOW_YEAR_FORMAT disabled)
    with pytest.raises(exceptions.BsnNoMatchWithBirthDate):
        services.validate_bsn_result(fake_sbvz_data, "1970", None)


def test_validate_bsn_result_with_missing_year_config(caplog, fake_sbvz_data):
    del config.config["DEFAULT"]["ALLOW_YEAR_FORMAT"]

    # Entering only the year and comparing with result
    # Should raise exception (ALLOW_YEAR_FORMAT removed from config)
    with pytest.raises(exceptions.BsnNoMatchWithBirthDate):
        services.validate_bsn_result(fake_sbvz_data, "1970", None)
