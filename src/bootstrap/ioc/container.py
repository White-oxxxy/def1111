from dishka import AsyncContainer, make_async_container

from src.bootstrap.ioc.providers.application.commands import CommandsProvider
from src.bootstrap.ioc.providers.infra.convertors import (
    ConvertorsProvider,
)
from src.bootstrap.ioc.providers.infra.db_convertors import DatabaseConvertorsProvider
from src.bootstrap.ioc.providers.infra.elasticsearch import ElasticsearchProvider
from src.bootstrap.ioc.providers.infra.event_bus import EventBusProvider
from src.bootstrap.ioc.providers.infra.event_store import EventStoreProvider
from src.bootstrap.ioc.providers.infra.projections import ProjectionsProvider
from src.bootstrap.ioc.providers.infra.readers import ReadersProvider
from src.bootstrap.ioc.providers.infra.s3 import S3Provider


def create_container() -> AsyncContainer:
    return make_async_container(
        ConvertorsProvider(),
        DatabaseConvertorsProvider(),
        ElasticsearchProvider(),
        EventBusProvider(),
        EventStoreProvider(),
        CommandsProvider(),
        ProjectionsProvider(),
        ReadersProvider(),
        S3Provider(),
    )
