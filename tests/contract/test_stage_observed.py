from dataclasses import replace

import pytest
from dishka import AsyncContainer

from src.application.command.stage.change_stage_topic.command import (
    ChangeStageTopicCommand,
)
from src.application.command.stage.discover_stage_instance.command import (
    DiscoverStageInstanceCommand,
)
from src.application.command.stage.end_stage_instance.command import (
    EndStageInstanceCommand,
)
from src.application.command.stage.observe_stage_started.command import (
    ObserveStageStartedCommand,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import InboxEventMapper, OutboxEventMapper
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageDeletionObservedIntegrationEvent,
    StageInstanceObservedIntegrationEvent,
    StageObservation,
    StageUpdateObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.observations.stage_factory import StageCommandFactory


async def test_stage_round_trip(
    stage_observation: StageObservation,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
    codec: SchemaRegistryCodec,
    container: AsyncContainer,
) -> None:
    event = stage_observation
    data = await codec.encode("observations", event)
    decoded = await codec.decode("observations", data, type(event))
    message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
    received = incoming.to_event(message)
    assert received == event
    with pytest.raises(IntegrationEventNotRegisteredException):
        outgoing.to_message(received)

    factory = await container.get(StageCommandFactory)
    command = factory.to_command(received)
    assert command.observation_id == event.observation_id
    assert command.observed_at == event.observed_at
    assert command.occurred_at is None

    assert (command.guild_id, command.channel_id, command.stage_instance_id) == (
        "11",
        "33",
        "44",
    )
    assert isinstance(
        event,
        (
            StageInstanceObservedIntegrationEvent,
            StageUpdateObservedIntegrationEvent,
            StageDeletionObservedIntegrationEvent,
        ),
    )
    assert command.source == event.source
    if isinstance(event, StageDeletionObservedIntegrationEvent):
        assert isinstance(command, EndStageInstanceCommand)
        return
    if isinstance(event, StageUpdateObservedIntegrationEvent):
        assert isinstance(command, ChangeStageTopicCommand)
        assert command.topic == "Вопросы"
    elif isinstance(event, StageInstanceObservedIntegrationEvent):
        if event.source == "gateway":
            assert isinstance(command, ObserveStageStartedCommand)
        else:
            assert isinstance(command, DiscoverStageInstanceCommand)
        assert command.topic == "Эфир"


async def test_reject_inconsistent_stage(
    container: AsyncContainer, stage_instance: StageInstanceObservedIntegrationEvent
) -> None:
    factory = await container.get(StageCommandFactory)
    for event in (
        replace(stage_instance, topic=" "),
        replace(stage_instance, topic="x" * 121),
        replace(stage_instance, stage_instance_id="bad"),
        replace(stage_instance, aggregate_version=1),
    ):
        with pytest.raises(InboxMessageRejectedException) as error:
            factory.to_command(event)
        assert error.value.event_id == event.event_id
