import json
from pathlib import Path

import pytest
from sqlalchemy import make_url, text

from src.infra.config_loader import load_config
from src.infra.db.engine import create_database_url, create_engine
from src.infra.db.settings import CockroachSettings


async def test_migration_connection(
    cockroach_url: str, config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = make_url(cockroach_url)
    monkeypatch.setenv("COCKROACH_PASSWORD", url.password or "")
    config_path.write_text(f"""
[cockroach]
host = {json.dumps(url.host)}
port = {url.port or 26257}
user = {json.dumps(url.username)}
database = {json.dumps(url.database)}
""")
    settings = load_config(CockroachSettings, "cockroach", config_path)
    engine = create_engine(
        settings, url=create_database_url(settings).set(query=url.query)
    )
    try:
        async with engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT current_database()"))
                == url.database
            )
    finally:
        await engine.dispose()
