from dataclasses import dataclass, field

from sqlalchemy import URL

from src.infra.config_loader import ConfigError, env_secret


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class CockroachSettings:
    host: str
    database: str
    user: str
    port: int = 26257
    password: str | None = field(
        init=False, repr=False, default_factory=env_secret("COCKROACH_PASSWORD")
    )

    def __post_init__(self) -> None:
        if not self.host.strip() or any(c in self.host for c in "/@?# "):
            raise ConfigError("Invalid cockroach.host")
        if not 1 <= self.port <= 65535:
            raise ConfigError("Invalid cockroach.port")
        if not self.database.strip():
            raise ConfigError("Invalid cockroach.database")
        if not self.user.strip():
            raise ConfigError("Invalid cockroach.user")

    @property
    def url(self) -> URL:
        return URL.create(
            "cockroachdb+asyncpg",
            host=self.host,
            port=self.port,
            database=self.database,
            username=self.user,
            password=self.password,
        )
