from dataclasses import dataclass, field
from urllib.parse import urlsplit

from src.infra.config_loader import ConfigError, env_secret


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class KafkaSettings:
    bootstrap_servers: tuple[str, ...]
    client_id: str = "discord-analytics"
    sasl_username: str | None = field(
        init=False, repr=False, default_factory=env_secret("KAFKA_SASL_USERNAME")
    )
    sasl_password: str | None = field(
        init=False, repr=False, default_factory=env_secret("KAFKA_SASL_PASSWORD")
    )

    def __post_init__(self) -> None:
        if not self.client_id.strip():
            raise ConfigError("Invalid kafka.client_id")
        if not self.bootstrap_servers:
            raise ConfigError("Missing kafka.bootstrap_servers")
        for server in self.bootstrap_servers:
            try:
                address = urlsplit(f"//{server}")
                port = address.port
            except ValueError:
                raise ConfigError("Invalid kafka.bootstrap_servers") from None
            if (
                not address.hostname
                or not port
                or address.username is not None
                or address.netloc != server
                or "," in server
                or any(c.isspace() for c in server)
            ):
                raise ConfigError("Invalid kafka.bootstrap_servers")
        if bool(self.sasl_username) != bool(self.sasl_password):
            raise ConfigError("Set both KAFKA_SASL_USERNAME and KAFKA_SASL_PASSWORD")


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class SchemaRegistrySettings:
    url: str
    auto_register: bool = False
    basic_auth_user_info: str | None = field(
        init=False,
        repr=False,
        default_factory=env_secret("SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO"),
    )

    def __post_init__(self) -> None:
        try:
            address = urlsplit(self.url)
            port = address.port
        except ValueError:
            raise ConfigError("Invalid schema_registry.url") from None
        if (
            address.scheme not in ("https", "http")
            or not address.hostname
            or port == 0
            or address.username is not None
            or address.query
            or address.fragment
            or any(c.isspace() for c in self.url)
        ):
            raise ConfigError("Invalid schema_registry.url")
        if self.basic_auth_user_info:
            user, _, password = self.basic_auth_user_info.partition(":")
            if not user or not password:
                raise ConfigError("Invalid SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO")
