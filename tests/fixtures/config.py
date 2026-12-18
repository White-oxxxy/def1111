from pathlib import Path

import pytest


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    path = tmp_path / "config.toml"
    path.touch()
    return path
