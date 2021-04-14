import json
import time
from typing import List, Union

from zeep.xsd import ComplexType, AnySimpleType

from bsn_to_name.bsn import BSNOpvragenVerifierenService, BSNOpvragenService


def _build_complex_object(wsdl_type: Union[AnySimpleType, ComplexType], obj: any) -> Union[List, ComplexType, None]:
    if obj is None:
        return None

    if isinstance(wsdl_type, AnySimpleType):
        return wsdl_type(obj)

    if isinstance(obj, list):
        return [_build_complex_object(wsdl_type, obj_in_obj) for obj_in_obj in obj]

    complex_object = wsdl_type()
    for i in range(len(wsdl_type.elements)):
        element_name, element = wsdl_type.elements[i]
        next_branch = obj[element_name] if isinstance(obj, dict) else obj[i]
        complex_object[element_name] = _build_complex_object(element.type, next_branch)
    return complex_object


class ServiceMock:  # pylint: disable=too-few-public-methods
    def __init__(self, mock_file_path: str, mock_type: ComplexType):
        super().__init__()
        with open(mock_file_path) as mock_file:
            self.mock_response = _build_complex_object(mock_type, json.load(mock_file))

    def mock_call_api(self) -> ComplexType:
        time.sleep(0.2)
        return self.mock_response


class BSNOpvragenVerifierenMock(BSNOpvragenVerifierenService):
    def __init__(self):
        super().__init__()
        self.mocker = ServiceMock(
            'resources/test/bsn-opvragenverifieren.json',
            self.factory.OpvragenVerifierenAntwoordBericht,
        )

    def call_api(self, message: Union[ComplexType, AnySimpleType]):
        return self.mocker.mock_call_api()


class BSNOpvragenMock(BSNOpvragenService):
    def __init__(self):
        super().__init__()
        self.mocker = ServiceMock(
            'resources/test/bsn-opvragen.json', self.factory.OpvragenPersoonsgegevensAntwoordBericht
        )

    def call_api(self, message: Union[ComplexType, AnySimpleType]):
        return self.mocker.mock_call_api()
