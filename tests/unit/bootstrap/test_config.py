from pathlib import Path
from traceback import format_exception

import pytest

from src.bootstrap.config import Config, Process, load_process_config
from src.bootstrap.ioc.container import create_container
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)
from src.infra.config_loader import ConfigError, load_config
from src.infra.db.settings import CockroachSettings


@pytest.fixture(autouse=True)
def clear_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "COCKROACH_PASSWORD",
        "KAFKA_SASL_USERNAME",
        "KAFKA_SASL_PASSWORD",
        "SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    ("path", "host", "broker", "registry"),
    [
        ("config/config.toml", "127.0.0.1", "127.0.0.1:9092", "http://127.0.0.1:8081"),
        (
            "config/docker.toml",
            "cockroach",
            "kafka:29092",
            "http://schema_registry:8081",
        ),
    ],
)
def test_connection_addresses(path: str, host: str, broker: str, registry: str) -> None:
    config = load_process_config("outbox", path)
    assert config.cockroach is not None
    assert config.cockroach.url.host == host
    assert config.cockroach.url.port == 26257
    assert config.cockroach.url.drivername == "cockroachdb+asyncpg"
    assert config.kafka is not None
    assert config.kafka.bootstrap_servers == (broker,)
    assert config.schema_registry is not None
    assert config.schema_registry.url == registry
    assert config.schema_registry.auto_register


@pytest.mark.parametrize("process", ["consumer", "outbox"])
async def test_container_resolves_connections(
    process: Process, config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path.write_text("""
[logging]
[cockroach]
host = "db"
user = "analytics"
database = "analytics"
[kafka]
bootstrap_servers = ["one:9092", "two:9092"]
[schema_registry]
url = "https://registry"
""")
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    monkeypatch.setenv("COCKROACH_PASSWORD", "private@:/db")
    monkeypatch.setenv("KAFKA_SASL_USERNAME", "private-user")
    monkeypatch.setenv("KAFKA_SASL_PASSWORD", "private-key")
    monkeypatch.setenv("SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO", "user:private-key")
    async with create_container(process=process) as container:
        config_path.write_text("")
        config = await container.get(Config)
        db = await container.get(CockroachSettings)
        kafka = await container.get(KafkaSettings)
        registry = await container.get(SchemaRegistrySettings)
        assert db is config.cockroach
        assert db.url.database == "analytics"
        assert db.url.password == "private@:/db"
        assert kafka is config.kafka
        assert kafka.bootstrap_servers == ("one:9092", "two:9092")
        assert kafka.sasl_username == "private-user"
        assert kafka.sasl_password == "private-key"
        assert registry is config.schema_registry
        assert registry.basic_auth_user_info == "user:private-key"
        assert not registry.auto_register
        assert "private" not in repr(config)
        assert "private" not in str(db.url)


@pytest.mark.parametrize(
    ("process", "section"),
    [
        ("api", "s3"),
        ("commands", "cockroach"),
        ("projections", "elasticsearch"),
        ("consumer", "kafka"),
        ("outbox", "schema_registry"),
        ("media", "collector"),
    ],
)
def test_missing_section_prevents_start(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, process: Process, section: str
) -> None:
    text = Path("config/config.toml").read_text()
    config_path.write_text(text.replace(f"[{section}]", "[unused]"))
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    with pytest.raises(ConfigError, match=section):
        create_container(process=process)


@pytest.mark.parametrize("process", ["api", "commands", "projections", "media"])
def test_local_processing_ignores_broker_settings(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, process: Process
) -> None:
    monkeypatch.setenv("KAFKA_SASL_USERNAME", "unpaired")
    config_path.write_text(
        Path("config/config.toml").read_text()
        + '\n[collector]\nurl = "https://collector/media/"\n'
    )
    config = load_process_config(process, config_path)
    assert config.kafka is None
    assert config.schema_registry is None
    assert (config.collector is not None) == (process == "media")
    assert (config.elasticsearch is not None) == (process in ("api", "projections"))


@pytest.mark.parametrize(
    "text",
    [
        '[cockroach]\nhost="db"\nuser="app"\ndatabase="db"\nport=65536',
        '[cockroach]\nhost="db"\nuser="app"\ndatabase="db"\npassword="private"',
        "[kafka]\nbootstrap_servers=[]",
        '[kafka]\nbootstrap_servers=["host"]',
        '[kafka]\nbootstrap_servers=["host:99999"]',
        '[kafka]\nbootstrap_servers=["user:private@host:9092"]',
        '[kafka]\nbootstrap_servers=["host:9092"]\nsasl_password="private"',
        '[schema_registry]\nurl="https://user:private@registry"',
        '[schema_registry]\nurl="http://registry"\nbasic_auth_user_info="user:private"',
        '[schema_registry]\nurl="https://registry?key=private"',
    ],
)
def test_invalid_connection_settings(config_path: Path, text: str) -> None:
    config_path.write_text(text)
    with pytest.raises(ConfigError) as error:
        load_config(Config, path=config_path)
    assert "private" not in "".join(format_exception(error.value))


def test_database_only_for_migrations(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path.write_text(
        '[cockroach]\nhost="db"\nuser="app"\ndatabase="db"\n'
        '[kafka]\nbootstrap_servers=["host:9092"]'
    )
    monkeypatch.setenv("KAFKA_SASL_PASSWORD", "private")
    db = load_config(CockroachSettings, "cockroach", config_path)
    assert db.url.username == "app"
    with pytest.raises(ConfigError, match="KAFKA_SASL_USERNAME"):
        load_config(KafkaSettings, "kafka", config_path)
