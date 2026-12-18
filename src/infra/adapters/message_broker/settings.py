from dataclasses import dataclass, field
from typing import Literal


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class KafkaSettings:
    bootstrap_servers: tuple[str, ...]
    client_id: str = "discord-analytics"
    partitioner: str = "consistent_random"
    enable_idempotence: bool = True
    acks: Literal[0, 1, -1, "all"] = "all"
    sasl_use_ssl: bool = True
    sasl_username: str | None = field(default=None, repr=False)
    sasl_password: str | None = field(default=None, repr=False)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class SchemaRegistrySettings:
    url: str
    auto_register: bool = False
    basic_auth_user_info: str | None = field(default=None, repr=False)
