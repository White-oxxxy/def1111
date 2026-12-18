from dataclasses import replace

import pytest
from adaptix.load_error import LoadError
from dishka import AsyncContainer

from src.application.command.voice.interrupt_voice_observation.command import (
    InterruptVoiceObservationCommand,
)
from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.reconcile_voice_state.command import (
    ReconcileVoiceStateCommand,
)
from src.domain.values.voice.base import VoiceFlagsValue
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import InboxEventMapper, OutboxEventMapper
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.convertor import (
    IntegrationEventConvertor,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservation,
    VoiceObservationInterruptedIntegrationEvent,
    VoiceStateObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.protobuf.convertor import ProtobufEventConvertor
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.observations.voice_factory import VoiceCommandFactory


async def test_voice_round_trip(
    voice_observation: VoiceObservation,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
    codec: SchemaRegistryCodec,
    container: AsyncContainer,
) -> None:
    event = voice_observation
    data = await codec.encode("observations", event)
    decoded = await codec.decode("observations", data, type(event))
    message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
    received = incoming.to_event(message)
    assert received == event
    with pytest.raises(IntegrationEventNotRegisteredException):
        outgoing.to_message(received)

    factory = await container.get(VoiceCommandFactory)
    command = factory.to_command(received)
    assert command.observation_id == event.observation_id
    assert command.observed_at == event.observed_at
    assert command.occurred_at is None

    assert command.guild_id == "11" and command.user_id == "22"
    assert isinstance(
        event,
        (
            VoiceStateObservedIntegrationEvent,
            VoiceObservationInterruptedIntegrationEvent,
        ),
    )
    assert command.source == event.source
    if isinstance(event, VoiceObservationInterruptedIntegrationEvent):
        assert isinstance(command, InterruptVoiceObservationCommand)
        return
    assert isinstance(event, VoiceStateObservedIntegrationEvent)
    if event.source == "gateway":
        assert isinstance(command, ObserveVoiceStateCommand)
    else:
        assert isinstance(command, ReconcileVoiceStateCommand)
    if event.connected:
        assert command.channel_id == "33"
        assert command.flags == VoiceFlagsValue(
            muted=False,
            deafened=True,
            self_muted=True,
            self_deafened=False,
            suppressed=True,
        )
    else:
        assert command.channel_id is command.flags is None


async def test_reject_inconsistent_state(
    container: AsyncContainer, connected_voice: VoiceStateObservedIntegrationEvent
) -> None:
    factory = await container.get(VoiceCommandFactory)
    for event in (
        replace(connected_voice, connected=False),
        replace(connected_voice, flags=None),
        replace(connected_voice, channel_id=None),
        replace(connected_voice, aggregate_id="wrong"),
        replace(connected_voice, user_id=""),
    ):
        with pytest.raises(InboxMessageRejectedException) as error:
            factory.to_command(event)
        assert error.value.event_id == event.event_id


def test_missing_connection_marker_is_not_a_disconnect(
    connected_voice: VoiceStateObservedIntegrationEvent,
) -> None:
    leave = replace(connected_voice, connected=False, channel_id=None, flags=None)
    message = ProtobufEventConvertor.to_message(leave)
    assert message.HasField("connected")
    message.ClearField("connected")

    with pytest.raises(LoadError):
        IntegrationEventConvertor.from_dict(
            ProtobufEventConvertor.to_dict(message), type(leave)
        )


def test_missing_flag_is_not_false(
    connected_voice: VoiceStateObservedIntegrationEvent,
) -> None:
    data = ProtobufEventConvertor.to_dict(
        ProtobufEventConvertor.to_message(connected_voice)
    )
    assert data["flags"].pop("muted") is False
    with pytest.raises(LoadError):
        IntegrationEventConvertor.from_dict(data, type(connected_voice))
