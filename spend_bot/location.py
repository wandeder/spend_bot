import requests
from dadata import Dadata

from spend_bot.config import get_env


def _get_first_currency(dadata_client, country_name):
    suggestions = dadata_client.suggest("currency", country_name)
    return suggestions[0] if suggestions else {"data": {}}


def _get_country_name(response_data):
    collection = response_data.get("GeoObjectCollection", {})
    members = collection.get("featureMember", [])
    if not members:
        return ""
    address = (
        members[0]
        .get("GeoObject", {})
        .get("metaDataProperty", {})
        .get("GeocoderMetaData", {})
        .get("Address", {})
    )
    components = address.get("Components", [])
    if not components:
        return ""
    if components[0].get("kind") == "country":
        return components[0].get("name", "")
    return ""


def _get_rates():
    FIXER_URL = get_env("FIXER_URL", "")
    fixer_query = {
        "app_id": get_env("FIXER_KEY"),
        "base": "USD",
    }
    response = requests.get(FIXER_URL, params=fixer_query, timeout=10)
    return response.json().get("rates", {})


def get_location_reply(location):
    YANDEX_GEO_URL = get_env("YANDEX_GEO_URL", "")
    lat = location.latitude
    lon = location.longitude
    currency = {"data": {}}
    yandex_query = {
        "results": "1",
        "geocode": f"{lon},{lat}",
        "apikey": get_env("YANDEX_GEO_KEY"),
        "format": "json",
    }
    result = {
        "Страна: ": "",
        "Валюта: ": "",
        "Код валюты: ": "",
        "10 USD = ": 0,
        "1000 RUB = ": 0,
    }

    response = requests.get(YANDEX_GEO_URL, params=yandex_query, timeout=10)

    data = response.json().get("response", {})
    country_name = _get_country_name(data)
    if country_name:
        result["Страна: "] = country_name

        dadata_key = get_env("DADATA_KEY")
        if dadata_key:
            dadata = Dadata(dadata_key)
            currency = _get_first_currency(dadata, country_name)

        if currency.get("data", {}).get("name"):
            result["Валюта: "] = currency.get("data", {}).get("name")
            result["Код валюты: "] = currency.get("data", {}).get("strcode")

    rates = _get_rates()
    currency_code = result["Код валюты: "]
    usd_rate = rates.get(currency_code)
    rub_rate = rates.get("RUB")
    if usd_rate:
        result["10 USD = "] = round(10 * usd_rate, 0)
    if usd_rate and rub_rate:
        result["1000 RUB = "] = round((1000 / rub_rate) * usd_rate, 0)

    res_str = [f"{key}{result[key]}\n" for key in result]
    return "".join(res_str)
