import os
import tomllib
from collections.abc import Callable
from pathlib import Path

from adaptix import DebugTrail, ExtraForbid, Retort, name_mapping
from adaptix.load_error import (
    ExtraFieldsLoadError,
    LoadError,
    NoRequiredFieldsLoadError,
    UnionLoadError,
)
from adaptix.struct_trail import get_trail

DEFAULT_CONFIG_PATH = "./config/config.toml"

_retort = Retort(
    recipe=[name_mapping(extra_in=ExtraForbid())],
    debug_trail=DebugTrail.DISABLE,
)


class ConfigError(ValueError):
    pass


def env_secret(name: str) -> Callable[[], str | None]:
    return lambda: os.getenv(name) or None


def load_config[T](
    config_type: type[T],
    config_scope: str | tuple[str, ...] | None = None,
    path: str | Path | None = None,
) -> T:
    if path is None:
        path = os.getenv("CONFIG_PATH", DEFAULT_CONFIG_PATH)

    try:
        with Path(path).open("rb") as file:
            document: dict[str, object] = tomllib.load(file)
    except OSError:
        raise ConfigError(f"Cannot read TOML configuration at {path}") from None
    except ValueError:
        raise ConfigError(f"Invalid TOML configuration at {path}") from None

    data: object = document
    if isinstance(config_scope, tuple):
        for section in config_scope:
            if section not in document:
                raise ConfigError(f"Missing configuration section {section}")
        data = {section: document[section] for section in config_scope}
    elif config_scope is not None:
        if config_scope not in document:
            raise ConfigError(f"Missing configuration section {config_scope}")
        data = document[config_scope]

    try:
        return _retort.load(data, config_type)
    except LoadError:
        pass

    try:
        return _retort.replace(debug_trail=DebugTrail.FIRST).load(data, config_type)
    except LoadError as err:
        parts = [config_scope] if isinstance(config_scope, str) else []
        parts.extend(map(str, get_trail(err)))
        if isinstance(err, UnionLoadError):
            err = err.exceptions[-1]
            parts.extend(map(str, get_trail(err)))
        if isinstance(err, (NoRequiredFieldsLoadError, ExtraFieldsLoadError)):
            parts.append(", ".join(sorted(err.fields)))
        location = ".".join(parts) or config_type.__name__
        raise ConfigError(f"Invalid configuration at {location}") from None
