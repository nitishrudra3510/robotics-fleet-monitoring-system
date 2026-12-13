import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env", override=False)

DEFAULT_DATABASE_URL = (
    f"sqlite:///{(BACKEND_DIR / 'data' / 'robotics_fleet.db').as_posix()}"
)
DATABASE_URL = os.getenv("ROBOTICS_DATABASE_URL", DEFAULT_DATABASE_URL)
DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

try:
    SIMULATION_INTERVAL_SECONDS = float(
        os.getenv("ROBOTICS_SIMULATION_INTERVAL_SECONDS", "5")
    )
except ValueError as error:
    raise ValueError(
        "ROBOTICS_SIMULATION_INTERVAL_SECONDS must be a positive number."
    ) from error

if SIMULATION_INTERVAL_SECONDS <= 0:
    raise ValueError(
        "ROBOTICS_SIMULATION_INTERVAL_SECONDS must be a positive number."
    )


def load_cors_origins(
    environment: Mapping[str, str] | None = None,
) -> list[str]:
    values = os.environ if environment is None else environment
    configured_origins = values.get("CORS_ALLOWED_ORIGINS")
    if configured_origins is None:
        return DEFAULT_CORS_ORIGINS.copy()

    origins: list[str] = []
    for configured_origin in configured_origins.split(","):
        origin = configured_origin.strip().rstrip("/")
        if not origin:
            continue
        parsed_origin = urlsplit(origin)
        if (
            parsed_origin.scheme not in {"http", "https"}
            or not parsed_origin.netloc
            or not parsed_origin.hostname
            or parsed_origin.path
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.username
            or parsed_origin.password
        ):
            raise ValueError(
                "CORS_ALLOWED_ORIGINS must contain comma-separated HTTP(S) "
                "origins without paths or credentials."
            )
        if origin not in origins:
            origins.append(origin)

    if not origins:
        raise ValueError("CORS_ALLOWED_ORIGINS must contain at least one origin.")
    return origins


@dataclass(frozen=True)
class MQTTSettings:
    enabled: bool
    broker_host: str
    broker_port: int
    username: str | None
    password: str | None
    client_id: str


def load_mqtt_settings(
    environment: Mapping[str, str] | None = None,
) -> MQTTSettings:
    values = os.environ if environment is None else environment
    enabled_value = values.get("MQTT_ENABLED", "false").strip().lower()
    if enabled_value not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
        raise ValueError("MQTT_ENABLED must be a boolean value.")
    enabled = enabled_value in {"true", "1", "yes", "on"}

    try:
        broker_port = int(values.get("MQTT_BROKER_PORT", "1883"))
    except ValueError as error:
        raise ValueError("MQTT_BROKER_PORT must be an integer.") from error
    if not 1 <= broker_port <= 65535:
        raise ValueError("MQTT_BROKER_PORT must be between 1 and 65535.")

    broker_host = values.get("MQTT_BROKER_HOST", "127.0.0.1").strip()
    client_id = values.get("MQTT_CLIENT_ID", "robotics-fleet-api").strip()
    if not broker_host:
        raise ValueError("MQTT_BROKER_HOST must not be empty.")
    if not client_id:
        raise ValueError("MQTT_CLIENT_ID must not be empty.")

    return MQTTSettings(
        enabled=enabled,
        broker_host=broker_host,
        broker_port=broker_port,
        username=values.get("MQTT_USERNAME") or None,
        password=values.get("MQTT_PASSWORD") or None,
        client_id=client_id,
    )
