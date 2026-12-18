from adaptix import P
from adaptix.conversion import impl_converter, link_function

from src.application.command.media.store_message_media.command import (
    StoreMessageMediaCommand,
)
from src.application.ports.media_storage.metadata import MediaUpload
from src.application.ports.media_storage.reference import MediaReference
from src.infra.adapters.message_broker.integration_events.media import (
    MediaStagedIntegrationEvent,
)


@impl_converter
def _reference(event: MediaStagedIntegrationEvent) -> MediaReference: ...


@impl_converter(recipe=[link_function(_reference, P.reference)])
def _upload(event: MediaStagedIntegrationEvent) -> MediaUpload: ...


class MediaStagedConvertor:
    @staticmethod
    @impl_converter(recipe=[link_function(_upload, P.upload)])
    def to_command(event: MediaStagedIntegrationEvent) -> StoreMessageMediaCommand: ...
