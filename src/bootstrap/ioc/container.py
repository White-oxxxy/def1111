from dishka import AsyncContainer, make_async_container

from src.bootstrap.ioc.providers.infra.convertors import (
    ConvertorsProvider,
)
from src.bootstrap.ioc.providers.infra.elasticsearch import ElasticsearchProvider
from src.bootstrap.ioc.providers.infra.s3 import S3Provider


def create_container() -> AsyncContainer:
    return make_async_container(
        ConvertorsProvider(),
        ElasticsearchProvider(),
        S3Provider(),
    )
