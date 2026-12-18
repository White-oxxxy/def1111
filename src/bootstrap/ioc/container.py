from dishka import AsyncContainer, Provider, make_async_container

from src.bootstrap.config import Process, load_process_config
from src.bootstrap.ioc.providers.application.commands import CommandsProvider
from src.bootstrap.ioc.providers.application.projections import (
    ProjectionHandlersProvider,
)
from src.bootstrap.ioc.providers.config import ConfigProvider
from src.bootstrap.ioc.providers.infra.convertors import (
    ConvertorsProvider,
)
from src.bootstrap.ioc.providers.infra.database import DatabaseProvider
from src.bootstrap.ioc.providers.infra.db_convertors import DatabaseConvertorsProvider
from src.bootstrap.ioc.providers.infra.elasticsearch import ElasticsearchProvider
from src.bootstrap.ioc.providers.infra.event_bus import EventBusProvider
from src.bootstrap.ioc.providers.infra.event_store import EventStoreProvider
from src.bootstrap.ioc.providers.infra.inbox_outbox import InboxOutboxProvider
from src.bootstrap.ioc.providers.infra.media_files import MediaFilesProvider
from src.bootstrap.ioc.providers.infra.media_source import MediaSourceProvider
from src.bootstrap.ioc.providers.infra.message_broker import MessageBrokerProvider
from src.bootstrap.ioc.providers.infra.projections import ProjectionsProvider
from src.bootstrap.ioc.providers.infra.readers import ReadersProvider
from src.bootstrap.ioc.providers.infra.s3 import S3Provider
from src.bootstrap.ioc.providers.infra.transactional_manager import (
    TransactionalManagerProvider,
)


def create_container(
    *overrides: Provider, process: Process | None = None
) -> AsyncContainer:
    config = load_process_config(process) if process is not None else None
    return make_async_container(
        ConfigProvider(config),
        ConvertorsProvider(),
        DatabaseProvider(),
        DatabaseConvertorsProvider(),
        ElasticsearchProvider(),
        TransactionalManagerProvider(),
        EventBusProvider(),
        EventStoreProvider(),
        InboxOutboxProvider(),
        MediaFilesProvider(),
        MediaSourceProvider(),
        MessageBrokerProvider(),
        CommandsProvider(),
        ProjectionHandlersProvider(),
        ProjectionsProvider(),
        ReadersProvider(),
        S3Provider(),
        *overrides,
    )
