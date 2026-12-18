from dataclasses import replace
from uuid import uuid4

import pytest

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
from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.mappers import (
    InboxEventMapper,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageDeletionObservedIntegrationEvent,
    MessageObservation,
    MessageObservedIntegrationEvent,
    MessagesBulkDeletionObservedIntegrationEvent,
    MessageUpdateObservedIntegrationEvent,
    ObservedContent,
    ObservedMedia,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.observations.factory import MessageCommandFactory


@pytest.mark.parametrize(
    "content",
    [
        None,
        ObservedContent(text="", media=()),
        ObservedContent(text="Привет"),
        ObservedContent(
            media=(
                ObservedMedia(
                    media_id="99",
                    kind="gif",
                    source="attachment",
                    filename="a.gif",
                    content_type="image/gif",
                ),
                ObservedMedia(media_id="88", kind="sticker", source="sticker"),
            )
        ),
    ],
)
async def test_gateway_observation(
    message_command_factory: MessageCommandFactory,
    observation: MessageObservedIntegrationEvent,
    content: ObservedContent | None,
    incoming: InboxEventMapper,
    codec: SchemaRegistryCodec,
) -> None:
    event = replace(observation, content=content)
    data = await codec.encode("observations", event)
    decoded = await codec.decode("observations", data, MessageObservedIntegrationEvent)
    inbox = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
    received = incoming.to_event(inbox)
    assert isinstance(received, MessageObservedIntegrationEvent)
    assert received == event
    command = message_command_factory.to_command(received)
    assert isinstance(command, ObserveMessageCreatedCommand)
    assert command.message_type == 0
    assert command.author_is_bot is False
    assert command.observation_id == event.observation_id
    assert command.occurred_at == event.sent_at
    assert command.observed_at == event.observed_at
    if content is None:
        assert command.content is None
        return

    assert command.content is not None
    if content.text is None:
        assert command.content.text is None
    else:
        assert command.content.text is not None
        assert command.content.text.value == content.text
    if content.media is None:
        assert command.content.media is None
    else:
        assert command.content.media is not None
        assert [m.media_discord_id.value for m in command.content.media] == [
            m.media_id for m in content.media
        ]
        assert all(m.url is None for m in command.content.media)


def test_history_webhook(
    message_command_factory: MessageCommandFactory,
    observation: MessageObservedIntegrationEvent,
) -> None:
    event = replace(
        observation,
        source="history",
        author_id=None,
        author_is_bot=None,
        webhook_id="99",
        edited_at=observation.observed_at,
        message_type=999,
    )
    command = message_command_factory.to_command(event)
    assert isinstance(command, ImportMessageCommand)
    assert command.author_id is None
    assert command.webhook_id == "99"
    assert command.message_type == 999
    assert command.edited_at == observation.observed_at


def test_reject_inconsistent_observation(
    message_command_factory: MessageCommandFactory,
    observation: MessageObservedIntegrationEvent,
) -> None:
    for event in (
        replace(observation, aggregate_id=str(uuid4())),
        replace(observation, webhook_id="55"),
        replace(observation, content=ObservedContent()),
        replace(observation, guild_id=""),
    ):
        with pytest.raises(InboxMessageRejectedException) as error:
            message_command_factory.to_command(event)
        assert error.value.event_id == event.event_id


async def test_gateway_change_round_trip(
    message_command_factory: MessageCommandFactory,
    message_change: MessageObservation,
    incoming: InboxEventMapper,
    codec: SchemaRegistryCodec,
    contracts: IntegrationEventTypeMap,
) -> None:
    event = message_change
    assert not contracts.can_publish(type(event))
    data = await codec.encode("observations", event)
    decoded = await codec.decode("observations", data, type(event))
    inbox = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
    received = incoming.to_event(inbox)
    assert received == event
    command = message_command_factory.to_command(received)
    assert command.observation_id == event.observation_id
    assert command.observed_at == event.observed_at
    assert command.source == "gateway"
    if isinstance(event, MessageUpdateObservedIntegrationEvent):
        assert isinstance(command, ObserveMessageEditedCommand)
        assert command.message_id == event.message_id
        assert command.occurred_at == event.edited_at
        assert command.author_id == event.author_id
        assert command.content is not None and command.content.media is None
        assert command.content.text is not None and command.content.text.value == ""
    elif isinstance(event, MessageDeletionObservedIntegrationEvent):
        assert isinstance(command, ObserveMessageDeletedCommand)
        assert command.message_id == event.message_id
        assert command.occurred_at is None and command.author_id is None
    else:
        assert isinstance(event, MessagesBulkDeletionObservedIntegrationEvent)
        assert isinstance(command, ObserveMessagesBulkDeletedCommand)
        assert command.message_ids == event.message_ids
        assert command.occurred_at is None


def test_reject_empty_bulk_deletion(
    message_command_factory: MessageCommandFactory,
    observation: MessageObservedIntegrationEvent,
) -> None:
    event = MessagesBulkDeletionObservedIntegrationEvent(
        aggregate_id=observation.aggregate_id,
        observation_id=observation.observation_id,
        source="gateway",
        observed_at=observation.observed_at,
        guild_id=observation.guild_id,
        channel_id=observation.channel_id,
        message_ids=(),
    )
    with pytest.raises(InboxMessageRejectedException) as error:
        message_command_factory.to_command(event)
    assert error.value.event_id == event.event_id


def test_reject_update_without_edit_data(
    message_command_factory: MessageCommandFactory,
    observation: MessageObservedIntegrationEvent,
) -> None:
    event = MessageUpdateObservedIntegrationEvent(
        aggregate_id=observation.aggregate_id,
        observation_id=observation.observation_id,
        source="gateway",
        observed_at=observation.observed_at,
        guild_id=observation.guild_id,
        channel_id=observation.channel_id,
        message_id=observation.message_id,
    )
    with pytest.raises(InboxMessageRejectedException) as error:
        message_command_factory.to_command(event)
    assert error.value.event_id == event.event_id


@pytest.mark.parametrize(
    "item",
    [
        ObservedMedia(media_id=" ", kind="image", source="attachment"),
        ObservedMedia(media_id="42", kind="gif", source="sticker"),
        ObservedMedia(media_id="42", kind="sticker", source="attachment"),
    ],
)
def test_reject_inconsistent_media(
    message_command_factory: MessageCommandFactory,
    observation: MessageObservedIntegrationEvent,
    item: ObservedMedia,
) -> None:
    event = replace(observation, content=ObservedContent(media=(item,)))
    with pytest.raises(InboxMessageRejectedException) as error:
        message_command_factory.to_command(event)
    assert error.value.event_id == observation.event_id
