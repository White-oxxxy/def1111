from pathlib import Path
from traceback import format_exception

import pytest
from dishka import AsyncContainer

from src.bootstrap.config import Config
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings
from src.infra.adapters.log.config import LoggingConfig
from src.infra.adapters.media_source.settings import CollectorMediaSettings
from src.infra.adapters.s3.settings import S3Settings
from src.infra.config_loader import ConfigError, load_config


def test_default_config_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    path = tmp_path / "config" / "config.toml"
    path.parent.mkdir()
    path.write_text('[logging]\nformat = "console"\n')

    assert load_config(Config).logging.format == "console"


def test_explicit_path_and_scope(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    config_path.write_text('[logging]\nlevel = "ERROR"\n')
    path = config_path.with_name("custom.toml")
    path.write_text('[logging]\nlevel = "DEBUG"\n[s3]\n')

    assert load_config(Config).logging.level == "ERROR"
    assert load_config(LoggingConfig, "logging", path) == LoggingConfig(level="DEBUG")


async def test_container_config(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, container: AsyncContainer
) -> None:
    config_path.write_text(
        """[elasticsearch]
url = "http://search:9200"

[collector]
url = "https://collector/media/"

[s3]
bucket = "media"
"""
    )
    monkeypatch.setenv("ELASTICSEARCH_URL", "http://ignored:9200")
    monkeypatch.setenv("ELASTICSEARCH_API_KEY", "sensitive-value-key")
    monkeypatch.setenv("COLLECTOR_MEDIA_TOKEN", "sensitive-value-token")

    config = await container.get(Config)
    config_path.write_text("")
    search = await container.get(ElasticsearchSettings)
    collector = await container.get(CollectorMediaSettings)

    assert search is config.elasticsearch
    assert search.url == "http://search:9200"
    assert search.api_key == "sensitive-value-key"
    assert collector is config.collector
    assert collector.token == "sensitive-value-token"
    assert await container.get(S3Settings) == S3Settings(bucket="media")
    assert "sensitive-value" not in repr(config)


@pytest.mark.parametrize(
    ("text", "field"),
    [
        ('[elasticsearch]\napi_key = "sensitive-value"', "elasticsearch.api_key"),
        (
            '[collector]\nurl = "https://collector"\ntoken = "sensitive-value"',
            "collector.token",
        ),
        (
            '[media_upload]\nmax_attempts = "sensitive-value"',
            "media_upload.max_attempts",
        ),
        ('[logging]\nunknown = "sensitive-value"', "logging.unknown"),
        ("[s3]", "s3.bucket"),
        ('[s3]\nbucket = "sensitive-value"\nregion = 1', "s3.region"),
        ('[logging]\nlevel = "sensitive-value', "TOML"),
    ],
)
def test_invalid_config(config_path: Path, text: str, field: str) -> None:
    config_path.write_text(text)

    with pytest.raises(ConfigError) as error:
        load_config(Config, path=config_path)

    assert field in str(error.value)
    assert "sensitive-value" not in "".join(format_exception(error.value))


def test_missing_section(config_path: Path) -> None:
    with pytest.raises(ConfigError, match="logging"):
        load_config(LoggingConfig, "logging", config_path)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="Cannot read TOML"):
        load_config(Config, path=tmp_path / "missing.toml")
