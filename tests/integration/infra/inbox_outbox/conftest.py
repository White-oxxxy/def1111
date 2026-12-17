import pytest
from sqlalchemy import Table

from src.infra.db.models.base import BaseModel


@pytest.fixture
def database_tables() -> list[Table]:
    return [
        BaseModel.metadata.tables["inbox"],
        BaseModel.metadata.tables["outbox"],
    ]
