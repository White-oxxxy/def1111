from dishka import AsyncContainer, make_async_container

from src.bootstrap.ioc.providers.infra.convertors import (
    ConvertorsProvider,
)
from src.bootstrap.ioc.providers.infra.db_convertors import DatabaseConvertorsProvider
from src.bootstrap.ioc.providers.infra.elasticsearch import ElasticsearchProvider
from src.bootstrap.ioc.providers.infra.event_store import EventStoreProvider
from src.bootstrap.ioc.providers.infra.projections import ProjectionsProvider
from src.bootstrap.ioc.providers.infra.readers import ReadersProvider
from src.bootstrap.ioc.providers.infra.s3 import S3Provider


def create_container() -> AsyncContainer:
    return make_async_container(
        ConvertorsProvider(),
        DatabaseConvertorsProvider(),
        ElasticsearchProvider(),
        EventStoreProvider(),
        ProjectionsProvider(),
        ReadersProvider(),
        S3Provider(),
    )
