import os
from dataclasses import dataclass
from dotenv import load_dotenv


load_dotenv()


def get_env(name, default=""):
    return os.getenv(name, default)


def get_list_env(name):
    raw = os.getenv(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class BotConfig:
    api_token: str
    chat_id: str
    categories: list[str]
    currencies: list[str]
    banks: list[str]


def load_bot_config():
    return BotConfig(
        api_token=get_env("API_TOKEN"),
        chat_id=get_env("CHAT_ID"),
        categories=get_list_env("CATEGORIES"),
        currencies=get_list_env("CURRENCIES"),
        banks=get_list_env("BANKS"),
    )
