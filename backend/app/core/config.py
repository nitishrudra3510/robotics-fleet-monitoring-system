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


@dataclass(frozen=True)
class AuthSettings:
    enabled: bool
    environment: str
    username: str | None
    password: str | None
    password_hash: str | None
    session_ttl_minutes: int
    cookie_secure: bool
    cookie_samesite: str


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


def load_api_key(environment: Mapping[str, str] | None = None) -> str | None:
    values = os.environ if environment is None else environment
    api_key = values.get("ROBOTICS_API_KEY")
    if api_key is None:
        return None
    api_key = api_key.strip()
    if not api_key:
        return None
    if len(api_key) > 256:
        raise ValueError("ROBOTICS_API_KEY must contain at most 256 characters.")
    return api_key


def load_auth_settings(
    environment: Mapping[str, str] | None = None,
) -> AuthSettings:
    values = os.environ if environment is None else environment
    enabled_value = values.get("ROBOTICS_AUTH_ENABLED", "false").strip().lower()
    if enabled_value not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
        raise ValueError("ROBOTICS_AUTH_ENABLED must be a boolean value.")
    enabled = enabled_value in {"true", "1", "yes", "on"}
    environment = values.get("ROBOTICS_ENVIRONMENT", "development").strip().lower()
    if environment not in {"development", "test", "production"}:
        raise ValueError(
            "ROBOTICS_ENVIRONMENT must be development, test, or production."
        )

    try:
        ttl = int(values.get("ROBOTICS_SESSION_TTL_MINUTES", "480"))
    except ValueError as error:
        raise ValueError(
            "ROBOTICS_SESSION_TTL_MINUTES must be an integer."
        ) from error
    if not 1 <= ttl <= 10080:
        raise ValueError(
            "ROBOTICS_SESSION_TTL_MINUTES must be between 1 and 10080."
        )

    secure_value = values.get("ROBOTICS_COOKIE_SECURE", "false").strip().lower()
    if secure_value not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
        raise ValueError("ROBOTICS_COOKIE_SECURE must be a boolean value.")
    cookie_secure = secure_value in {"true", "1", "yes", "on"}

    cookie_samesite = values.get(
        "ROBOTICS_COOKIE_SAMESITE", "lax"
    ).strip().lower()
    if cookie_samesite not in {"lax", "strict", "none"}:
        raise ValueError(
            "ROBOTICS_COOKIE_SAMESITE must be lax, strict, or none."
        )
    if cookie_samesite == "none" and not cookie_secure:
        raise ValueError(
            "ROBOTICS_COOKIE_SECURE must be true when SameSite is none."
        )

    username = values.get("ROBOTICS_AUTH_USERNAME") or None
    password = values.get("ROBOTICS_AUTH_PASSWORD") or None
    password_hash = values.get("ROBOTICS_AUTH_PASSWORD_HASH") or None
    if password_hash is not None:
        try:
            algorithm, iterations_text, salt, digest = password_hash.split("$", 3)
            iterations = int(iterations_text)
        except (ValueError, AttributeError) as error:
            raise ValueError(
                "ROBOTICS_AUTH_PASSWORD_HASH must use the PBKDF2 hash format."
            ) from error
        if (
            algorithm != "pbkdf2_sha256"
            or iterations < 200_000
            or not salt
            or not digest
        ):
            raise ValueError(
                "ROBOTICS_AUTH_PASSWORD_HASH must use the supported PBKDF2 format "
                "with at least 200000 iterations."
            )

    if enabled:
        if username is None:
            raise ValueError(
                "ROBOTICS_AUTH_USERNAME is required when authentication is enabled."
            )
        if password is None and password_hash is None:
            raise ValueError(
                "ROBOTICS_AUTH_PASSWORD or ROBOTICS_AUTH_PASSWORD_HASH is required "
                "when authentication is enabled."
            )
        if password is not None and len(password) < 12:
            raise ValueError(
                "ROBOTICS_AUTH_PASSWORD must contain at least 12 characters."
            )
        if password is not None and environment == "production" and len(password) < 16:
            raise ValueError(
                "ROBOTICS_AUTH_PASSWORD must contain at least 16 characters "
                "in production."
            )

    if environment == "production":
        if not enabled:
            raise ValueError(
                "ROBOTICS_AUTH_ENABLED must be true in production."
            )
        if not cookie_secure:
            raise ValueError(
                "ROBOTICS_COOKIE_SECURE must be true in production."
            )
        configured_origins = values.get("CORS_ALLOWED_ORIGINS")
        if not configured_origins:
            raise ValueError(
                "CORS_ALLOWED_ORIGINS must configure exact HTTPS origins "
                "in production."
            )
        for origin in configured_origins.split(","):
            origin = origin.strip().rstrip("/")
            parsed = urlsplit(origin)
            if parsed.scheme != "https":
                raise ValueError(
                    "CORS_ALLOWED_ORIGINS must contain only HTTPS origins "
                    "in production."
                )
            if parsed.hostname in {None, "*"}:
                raise ValueError(
                    "CORS_ALLOWED_ORIGINS must not contain wildcard origins "
                    "in production."
                )

    return AuthSettings(
        enabled=enabled,
        environment=environment,
        username=username,
        password=password,
        password_hash=password_hash,
        session_ttl_minutes=ttl,
        cookie_secure=cookie_secure,
        cookie_samesite=cookie_samesite,
    )
