from dishka import Provider, Scope, provide

from src.application.ports.media_storage.metadata import MediaFileDataMapper
from src.infra.adapters.media_files.adapter import SQLAlchemyMediaFileDataMapper


class MediaFilesProvider(Provider):
    media_files = provide(
        SQLAlchemyMediaFileDataMapper,
        provides=MediaFileDataMapper,
        scope=Scope.REQUEST,
    )
