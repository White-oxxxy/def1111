from adaptix import P
from adaptix.conversion import (
    allow_unlinked_optional,
    coercer,
    impl_converter,
    link,
    link_constant,
)

from src.application.command.message.import_message.command import ImportMessageCommand
from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_deleted.command import (
    ObserveMessageDeletedCommand,
)
from src.application.command.message.observe_message_edited.command import (
    ObserveMessageEditedCommand,
)
from src.application.command.message.observe_messages_bulk_deleted.command import (
    ObserveMessagesBulkDeletedCommand,
)
from src.domain.values.message.base import MessageTextValue
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MessageMediaKind,
    MessageMediaSource,
    MessageMediaValue,
)
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageDeletionObservedIntegrationEvent,
    MessageObservedIntegrationEvent,
    MessagesBulkDeletionObservedIntegrationEvent,
    MessageUpdateObservedIntegrationEvent,
    ObservedMedia,
)

_CONTENT = (
    link(P[ObservedMedia].media_id, P[MessageMediaValue].media_discord_id),
    coercer(str, MessageTextValue, MessageTextValue),
    coercer(str, MediaDiscordIdValue, lambda value: MediaDiscordIdValue(_value=value)),
    coercer(
        str,
        MediaFilenameDiscordValue,
        lambda value: MediaFilenameDiscordValue(_value=value),
    ),
    coercer(
        str, MediaContentTypeValue, lambda value: MediaContentTypeValue(_value=value)
    ),
    coercer(P.ANY, MessageMediaKind, MessageMediaKind),
    coercer(P.ANY, MessageMediaSource, MessageMediaSource),
    allow_unlinked_optional(P[MessageMediaValue].url),
)
_ORIGIN = (
    *_CONTENT,
    link(P.sent_at, P.occurred_at),
)


class MessageObservationConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            *_ORIGIN,
            link_constant(P[ObserveMessageCreatedCommand].source, value="gateway"),
        ]
    )
    def from_gateway(
        event: MessageObservedIntegrationEvent,
    ) -> ObserveMessageCreatedCommand: ...

    @staticmethod
    @impl_converter(
        recipe=[
            *_ORIGIN,
            link_constant(P[ImportMessageCommand].source, value="history"),
        ]
    )
    def from_history(
        event: MessageObservedIntegrationEvent,
    ) -> ImportMessageCommand: ...

    @staticmethod
    @impl_converter(recipe=[*_CONTENT, link(P.edited_at, P.occurred_at)])
    def from_update(
        event: MessageUpdateObservedIntegrationEvent,
    ) -> ObserveMessageEditedCommand: ...

    @staticmethod
    @impl_converter(recipe=[allow_unlinked_optional(P.author_id | P.occurred_at)])
    def from_delete(
        event: MessageDeletionObservedIntegrationEvent,
    ) -> ObserveMessageDeletedCommand: ...

    @staticmethod
    @impl_converter(recipe=[allow_unlinked_optional(P.occurred_at)])
    def from_bulk_delete(
        event: MessagesBulkDeletionObservedIntegrationEvent,
    ) -> ObserveMessagesBulkDeletedCommand: ...
