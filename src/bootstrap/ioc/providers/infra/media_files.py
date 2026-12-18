from dishka import Provider, Scope, provide

from src.application.ports.media_storage.metadata import MediaFileDataMapper
from src.infra.adapters.media_files.adapter import SQLAlchemyMediaFileDataMapper
from src.infra.adapters.media_files.convertor import MediaStagedConvertor
from src.infra.adapters.media_files.handler import MediaStagedHandler
from src.infra.adapters.media_files.processor import MediaUploadProcessor
from src.infra.adapters.media_files.validator import MediaStagedValidator


class MediaFilesProvider(Provider):
    validator = provide(MediaStagedValidator, scope=Scope.APP)
    convertor = provide(MediaStagedConvertor, scope=Scope.APP)
    media_staged = provide(MediaStagedHandler, scope=Scope.REQUEST)
    media_upload = provide(MediaUploadProcessor, scope=Scope.REQUEST)
    media_files = provide(
        SQLAlchemyMediaFileDataMapper,
        provides=MediaFileDataMapper,
        scope=Scope.REQUEST,
    )
