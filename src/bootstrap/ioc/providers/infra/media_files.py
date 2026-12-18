from dishka import Provider, Scope, provide

from src.application.ports.media_storage.metadata import MediaFileDataMapper
from src.infra.adapters.media_files.adapter import SQLAlchemyMediaFileDataMapper
from src.infra.adapters.media_files.handler import MediaStagedHandler
from src.infra.adapters.media_files.processor import MediaUploadProcessor


class MediaFilesProvider(Provider):
    media_staged = provide(MediaStagedHandler, scope=Scope.REQUEST)
    media_upload = provide(MediaUploadProcessor, scope=Scope.REQUEST)
    media_files = provide(
        SQLAlchemyMediaFileDataMapper,
        provides=MediaFileDataMapper,
        scope=Scope.REQUEST,
    )
