from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from dishka import AsyncContainer

from src.application.command.reaction.clear_emoji_reactions.command import (
    ClearEmojiReactionsCommand,
)
from src.application.command.reaction.clear_message_reactions.command import (
    ClearMessageReactionsCommand,
)
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_removed.command import (
    ObserveReactionRemovedCommand,
)
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.domain.values.reaction.base import EmojiKind, ReactionType
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import InboxEventMapper, OutboxEventMapper
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    EmojiReactionClearObservedIntegrationEvent,
    ObservedEmoji,
    ObservedReaction,
    ReactionAdditionObservedIntegrationEvent,
    ReactionObservation,
    ReactionRemovalObservedIntegrationEvent,
    ReactionSnapshotObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.observations.reaction_factory import ReactionCommandFactory


async def test_reaction_round_trip(
    reaction_observation: ReactionObservation,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
    codec: SchemaRegistryCodec,
    container: AsyncContainer,
) -> None:
    event = reaction_observation
    data = await codec.encode("observations", event)
    decoded = await codec.decode("observations", data, type(event))
    message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
    received = incoming.to_event(message)
    assert received == event
    with pytest.raises(IntegrationEventNotRegisteredException):
        outgoing.to_message(received)

    factory = await container.get(ReactionCommandFactory)
    command = factory.to_command(received)
    assert command.observation_id == event.observation_id
    assert command.observed_at == event.observed_at
    assert command.occurred_at is None
    assert (command.guild_id, command.channel_id, command.message_id) == (
        "11",
        "22",
        "33",
    )
    if isinstance(event, ReactionSnapshotObservedIntegrationEvent):
        assert isinstance(command, RecordReactionSnapshotCommand)
        assert command.source == "reconciliation"
        assert isinstance(command.reactions, frozenset)
        assert len(command.reactions) == len(event.reactions)
        assert {key.reaction_type for key in command.reactions} == {
            ReactionType(item.reaction_type) for item in event.reactions
        }
        return

    assert command.source == "gateway"
    if isinstance(event, ReactionAdditionObservedIntegrationEvent):
        assert isinstance(command, ObserveReactionAddedCommand)
        assert command.message_author_id == "55"
    elif isinstance(event, ReactionRemovalObservedIntegrationEvent):
        assert isinstance(command, ObserveReactionRemovedCommand)
    elif isinstance(event, EmojiReactionClearObservedIntegrationEvent):
        assert isinstance(command, ClearEmojiReactionsCommand)
        assert command.emoji_key.value == "18446744073709551615"
        return
    else:
        assert isinstance(command, ClearMessageReactionsCommand)
        return

    assert command.reaction.user_discord_id.value == "44"
    assert command.reaction.reaction_type is ReactionType.BURST
    assert command.reaction.emoji_key.kind is EmojiKind.CUSTOM
    assert command.reaction.emoji_key.value == "18446744073709551615"


async def test_reject_incomplete_or_inconsistent_snapshot(
    container: AsyncContainer,
) -> None:
    factory = await container.get(ReactionCommandFactory)
    observation_id = uuid4()
    key = ObservedReaction(
        user_id="42",
        emoji_key=ObservedEmoji(kind="unicode", value="🏳️‍🌈"),
        reaction_type="normal",
    )
    snapshot = ReactionSnapshotObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        guild_id="11",
        channel_id="22",
        message_id="33",
        source="reconciliation",
        observed_at=datetime.now(UTC),
        reactions=(key,),
        complete=True,
    )
    for event in (
        replace(snapshot, complete=False),
        replace(snapshot, aggregate_id=str(uuid4())),
        replace(snapshot, reactions=(key, key)),
        replace(
            snapshot,
            reactions=(
                replace(key, emoji_key=ObservedEmoji(kind="custom", value="bad")),
            ),
        ),
    ):
        with pytest.raises(InboxMessageRejectedException) as error:
            factory.to_command(event)
        assert error.value.event_id == event.event_id
