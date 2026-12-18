from pathlib import Path
from traceback import format_exception

import pytest

from src.bootstrap.config import Config, Process, load_process_config
from src.bootstrap.ioc.container import create_container
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)
from src.infra.adapters.log.exception import LoggingConfigurationException
from src.infra.adapters.media_files.exception import InvalidMediaUploadSettingsException
from src.infra.adapters.media_source.exception import (
    CollectorMediaConfigurationException,
)
from src.infra.adapters.message_broker.config_validator import KafkaConfigValidator
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)
from src.infra.adapters.s3.exception import S3ConfigurationException
from src.infra.config_loader import ConfigError, load_config
from src.infra.db.factory import CockroachEngineFactory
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
    url = CockroachEngineFactory(_settings=config.cockroach).create_url()
    assert url.host == host
    assert url.port == 26257
    assert url.drivername == "cockroachdb+asyncpg"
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
        url = CockroachEngineFactory(_settings=db).create_url()
        assert url.database == "analytics"
        assert url.password == "private@:/db"
        assert kafka is config.kafka
        assert kafka.bootstrap_servers == ("one:9092", "two:9092")
        assert kafka.sasl_username == "private-user"
        assert kafka.sasl_password == "private-key"
        assert registry is config.schema_registry
        assert registry.basic_auth_user_info == "user:private-key"
        assert not registry.auto_register
        assert "private" not in repr(config)
        assert "private" not in str(url)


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
    assert CockroachEngineFactory(_settings=db).create_url().username == "app"
    with pytest.raises(ConfigError, match="KAFKA_SASL_USERNAME"):
        load_config(KafkaSettings, "kafka", config_path)


def test_kafka_settings_are_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KAFKA_SASL_PASSWORD", "private")
    settings = KafkaSettings(bootstrap_servers=())
    assert settings.sasl_password is None
    with pytest.raises(ConfigError, match="bootstrap_servers"):
        KafkaConfigValidator.validate(settings)


def test_kafka_settings_from_toml(config_path: Path) -> None:
    config_path.write_text("""
[kafka]
bootstrap_servers = ["broker:9092"]
client_id = "custom"
partitioner = "consistent"
acks = -1
enable_idempotence = true
""")
    settings = load_config(KafkaSettings, "kafka", config_path)
    assert settings.client_id == "custom"
    assert settings.partitioner == "consistent"
    assert settings.acks == -1
    assert settings.enable_idempotence


@pytest.mark.parametrize(
    ("option", "error"),
    [
        ('partitioner = "random"', "partitioner"),
        ("acks = 1", "acks"),
        ("enable_idempotence = false", "enable_idempotence"),
        ("sasl_use_ssl = false", "TLS"),
    ],
)
def test_incompatible_kafka_configuration_prevents_start(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, option: str, error: str
) -> None:
    monkeypatch.setenv("KAFKA_SASL_USERNAME", "private-user")
    monkeypatch.setenv("KAFKA_SASL_PASSWORD", "private-password")
    config_path.write_text(f"""
[logging]
[cockroach]
host = "database"
user = "app"
database = "analytics"
[kafka]
bootstrap_servers = ["broker:9092"]
{option}
[schema_registry]
url = "https://registry"
""")
    with pytest.raises(ConfigError, match=error) as exc:
        load_process_config("outbox", config_path)
    assert "private" not in "".join(format_exception(exc.value))


@pytest.mark.parametrize(
    ("text", "exception"),
    [
        ('[logging]\nformat="xml"', LoggingConfigurationException),
        ('[elasticsearch]\nurl=""', ElasticsearchConfigurationException),
        ('[s3]\nbucket=""', S3ConfigurationException),
        ('[s3]\nbucket="files"\nsignature_version=""', S3ConfigurationException),
        ("[media_upload]\nlease_seconds=1", InvalidMediaUploadSettingsException),
        (
            '[collector]\nurl="https://collector"\ntimeout_seconds=0',
            CollectorMediaConfigurationException,
        ),
    ],
)
def test_adapter_validators_run_on_load(
    config_path: Path,
    text: str,
    exception: type[Exception],
) -> None:
    config_path.write_text(text)
    with pytest.raises(exception):
        load_config(Config, path=config_path)
