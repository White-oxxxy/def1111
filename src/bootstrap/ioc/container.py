from dishka import AsyncContainer, make_async_container

from src.bootstrap.ioc.providers.infra.convertors import (
    ConvertorsProvider,
)


def create_container() -> AsyncContainer:
    return make_async_container(
        ConvertorsProvider(),
    )
