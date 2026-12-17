import logging
from dataclasses import dataclass
from hashlib import sha256

from src.application.command.base import BaseCommandHandler
from src.application.command.media.store_message_media.command import (
    StoreMessageMediaCommand,
)
from src.application.command.media.store_message_media.exception import (
    InvalidMediaException,
    MediaFileConflictException,
    MediaNotAttachedException,
)
from src.application.handler_log import HandlerLogContext
from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    MediaUpload,
    UploadState,
)
from src.application.ports.media_storage.port import MediaStorage
from src.application.ports.transactional_manager import TransactionalManager
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event_store.base import AggregateType, EventStore, StreamKey

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class StoreMessageMediaCommandHandler(BaseCommandHandler[StoreMessageMediaCommand]):
    _event_store: EventStore
    _media_files: MediaFileDataMapper
    _media_storage: MediaStorage
    _transactional_manager: TransactionalManager

    async def handle(self, command: StoreMessageMediaCommand) -> None:
        reference = command.reference
        log_context = HandlerLogContext(
            logger=logger,
            handler_name=type(self).__name__,
            operation="command.handle",
            guild_discord_id=reference.guild_id,
            message_discord_id=reference.message_id,
            file_id=reference.file_id,
        )

        with log_context:
            upload = MediaUpload(
                reference=reference,
                content_type=command.media.content_type,
                size_bytes=len(command.media.data),
                checksum=sha256(command.media.data).hexdigest(),
            )
            async with self._transactional_manager.transaction():
                await self._check_attachment(upload)
                state = await self._media_files.reserve(upload)
                if state == UploadState.CONFLICT:
                    raise MediaFileConflictException()

            if state == UploadState.READY:
                log_context.unchanged = True

                return

            await self._media_storage.upload(
                key=reference.object_key,
                media=command.media,
            )

            async with self._transactional_manager.transaction():
                await self._check_attachment(upload)
                if not await self._media_files.mark_ready(upload):
                    raise MediaFileConflictException()

    async def _check_attachment(self, upload: MediaUpload) -> None:
        reference = upload.reference
        key = StreamKey(
            aggregate_type=AggregateType.MESSAGE,
            guild_id=reference.guild_id,
            entity_id=reference.message_id,
        )
        aggregate_id = await self._event_store.find_stream(key)
        if aggregate_id is None:
            raise MediaNotAttachedException()

        history = await self._event_store.load(aggregate_id)
        if not history:
            raise MediaNotAttachedException()

        message = MessageAggregate.rehydrate(history)
        if message.deleted_at is not None or message.content is None:
            raise MediaNotAttachedException()

        for item in message.content.media or ():
            if (
                item.media_discord_id.value == reference.media_id
                and item.source.value == reference.source
            ):
                if (
                    item.content_type is not None
                    and item.content_type.value != upload.content_type
                ):
                    raise InvalidMediaException()

                return

        raise MediaNotAttachedException()
