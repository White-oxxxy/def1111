from dataclasses import dataclass, replace

import pytest

from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.event.reaction import ReactionStateSnapshotRecordedDomainEvent
from src.domain.uuid7 import uuid7_native
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.exception.convertor import ConvertorException
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventAlreadyRegisteredException,
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
    InvalidIntegrationEventContractException,
)
from src.infra.adapters.inbox_outbox.mappers import (
    OutboxEventMapper,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.message import (
    MessageCreatedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction import (
    ReactionStateSnapshotRecordedIntegrationEvent,
)
from tests.factories.events import make_event


def test_partial_content(
    domain: DomainEventIntegrationEventConvertor,
    outgoing: OutboxEventMapper,
) -> None:
    event = make_event(MessageCreatedDomainEvent)
    converted = domain.to_integration_event(event)
    assert isinstance(converted, MessageCreatedIntegrationEvent)
    assert converted.content and converted.content.media
    assert converted.content.media[0].kind == "gif"
    assert converted.content.media[0].filename == "a.gif"
    assert converted.content.text == "Привет"
    event.content = MessageContentValue(text=MessageTextValue(""))
    message = outgoing.to_message(event)
    assert message.payload["content"] == {"text": "", "media": None}
    event.content = MessageContentValue(media=())
    message = outgoing.to_message(event)
    assert message.payload["content"] == {"text": None, "media": []}


def test_snapshot_is_ordered(domain: DomainEventIntegrationEventConvertor) -> None:
    event = make_event(ReactionStateSnapshotRecordedDomainEvent)
    converted = domain.to_integration_event(event)
    assert isinstance(converted, ReactionStateSnapshotRecordedIntegrationEvent)
    assert [item.user_discord_id for item in converted.reactions] == ["1", "2"]
    assert converted.reactions[0].reaction_type == "burst"
    assert converted.reactions[1].emoji_key.value == "👍"


def test_payload_cannot_replace_metadata(
    outgoing: OutboxEventMapper,
) -> None:
    outbox = outgoing.to_message(make_event(MessageCreatedDomainEvent))
    tampered = replace(
        outbox, payload={**outbox.payload, "event_id": str(uuid7_native())}
    )

    with pytest.raises(IntegrationEventConversionException):
        _ = outgoing.to_event(tampered)


def test_unknown_contract_and_invalid_payload(
    outgoing: OutboxEventMapper,
) -> None:
    outbox = outgoing.to_message(make_event(MessageCreatedDomainEvent))

    with pytest.raises(IntegrationEventNotRegisteredException):
        _ = outgoing.to_event(replace(outbox, source_context="Unknown"))

    with pytest.raises(IntegrationEventConversionException):
        _ = outgoing.to_event(replace(outbox, payload={}))


def test_map_registration_and_conflicts() -> None:
    contracts = IntegrationEventTypeMap()
    key = ("Analytics", "analytics.message.created", 1)
    contracts.register(MessageCreatedDomainEvent, MessageCreatedIntegrationEvent)
    contracts.register(MessageCreatedDomainEvent, MessageCreatedIntegrationEvent)
    assert key in contracts
    assert contracts.get(*key) is MessageCreatedIntegrationEvent
    assert (
        contracts.get_by_domain(MessageCreatedDomainEvent)
        is MessageCreatedIntegrationEvent
    )

    with pytest.raises(IntegrationEventAlreadyRegisteredException):
        contracts.register(
            ReactionStateSnapshotRecordedDomainEvent, MessageCreatedIntegrationEvent
        )

    with pytest.raises(IntegrationEventAlreadyRegisteredException):
        contracts.register(
            MessageCreatedDomainEvent, ReactionStateSnapshotRecordedIntegrationEvent
        )
    assert len(contracts) == 1
    assert ("Analytics", "analytics.reaction.snapshot_recorded", 1) not in contracts

    with pytest.raises(IntegrationEventNotRegisteredException):
        _ = contracts.get_by_domain(ReactionStateSnapshotRecordedDomainEvent)


def test_invalid_contract_is_a_convertor_error() -> None:
    contracts = IntegrationEventTypeMap()

    with pytest.raises(ConvertorException) as caught:
        contracts.register(MessageCreatedDomainEvent, BaseIntegrationEvent)
    assert isinstance(caught.value, InvalidIntegrationEventContractException)
    assert len(contracts) == 0


def test_invalid_and_conflicting_versions(contracts: IntegrationEventTypeMap) -> None:
    @dataclass(frozen=True, slots=True, kw_only=True)
    class InvalidVersion(MessageCreatedIntegrationEvent):
        event_version: int = 0

    @dataclass(frozen=True, slots=True, kw_only=True)
    class DuplicateVersion(MessageCreatedIntegrationEvent):
        event_version: int = 1

    with pytest.raises(InvalidIntegrationEventContractException):
        contracts.register(MessageCreatedDomainEvent, InvalidVersion)

    with pytest.raises(IntegrationEventAlreadyRegisteredException):
        contracts.register(MessageCreatedDomainEvent, DuplicateVersion)
    assert (
        contracts.get_by_domain(MessageCreatedDomainEvent)
        is MessageCreatedIntegrationEvent
    )


def test_incoming_contracts_do_not_change_domain_publication() -> None:
    @dataclass(frozen=True, slots=True, kw_only=True)
    class ExternalEvent(BaseIntegrationEvent):
        source_context: str = "Collector"
        event_type: str = "message.observed"

    @dataclass(frozen=True, slots=True, kw_only=True)
    class ExternalEventV2(ExternalEvent):
        event_version: int = 2

    contracts = IntegrationEventTypeMap()
    contracts.register_incoming(ExternalEvent)
    contracts.register_incoming(ExternalEventV2)
    contracts.register_incoming(ExternalEvent)

    assert len(contracts) == 2
    assert contracts.get("Collector", "message.observed", 1) is ExternalEvent
    assert contracts.get("Collector", "message.observed", 2) is ExternalEventV2
    assert not contracts.items()

    with pytest.raises(IntegrationEventAlreadyRegisteredException):
        contracts.register(MessageCreatedDomainEvent, ExternalEvent)

    contracts.register(MessageCreatedDomainEvent, MessageCreatedIntegrationEvent)

    with pytest.raises(IntegrationEventAlreadyRegisteredException):
        contracts.register_incoming(MessageCreatedIntegrationEvent)

    assert (
        contracts.get_by_domain(MessageCreatedDomainEvent)
        is MessageCreatedIntegrationEvent
    )


def test_outbox_rejects_collector_in_both_directions(
    outgoing: OutboxEventMapper, observation: MessageObservedIntegrationEvent
) -> None:
    with pytest.raises(IntegrationEventNotRegisteredException):
        outgoing.to_message(observation)

    row = OutboxMessageIntegrationEventConvertor.to_message(observation)
    with pytest.raises(IntegrationEventNotRegisteredException):
        outgoing.to_event(row)
