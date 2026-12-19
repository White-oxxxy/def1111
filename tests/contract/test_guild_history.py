from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import InboxEventMapper, OutboxEventMapper
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.guild_history import (
    GuildMemberRoleRecordedIntegrationEvent,
    GuildMembershipRecordedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_member import (
    GuildMemberSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.history_coverage import (
    CollectionCoverageChangedIntegrationEvent,
    GuildHistoryCoverageChangedIntegrationEvent,
)
from src.infra.adapters.message_broker.routing import KafkaEventRouter
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_member_history_and_retry(
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
    role_change: GuildMemberRoleRecordedIntegrationEvent,
    member_exit: GuildMembershipRecordedIntegrationEvent,
    corrected_exit: GuildMembershipRecordedIntegrationEvent,
    checkpoint: GuildHistoryCoverageChangedIntegrationEvent,
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
) -> None:
    router = KafkaEventRouter()
    for event in (
        member_snapshot,
        role_change,
        member_exit,
        member_exit,
        corrected_exit,
        checkpoint,
    ):
        topic, key = router.route(event)
        assert (topic, key) == ("discord.guilddirectory.members.v1", "11")
        data = await codec.encode(topic, event)
        decoded = await codec.decode(topic, data, type(event))
        message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
        assert "effective_at" not in message.payload
        assert incoming.to_event(message) == event
        with pytest.raises(IntegrationEventNotRegisteredException):
            outgoing.to_message(decoded)

    assert member_exit.effective_at == member_exit.observed_at
    assert member_exit.observed_at.date() < member_exit.accurate_at.date()
    assert corrected_exit.observed_at == member_exit.observed_at
    assert corrected_exit.effective_at.date() < member_exit.effective_at.date()
    assert corrected_exit.fact_id == member_exit.fact_id
    assert corrected_exit.event_id != member_exit.event_id
    assert corrected_exit.revision == member_exit.revision + 1
    assert checkpoint.stream_position == corrected_exit.stream_position


@pytest.mark.parametrize(
    "action", ["initial", "assigned", "removed", "role_deleted", "membership_ended"]
)
async def test_role_history(
    role_change: GuildMemberRoleRecordedIntegrationEvent,
    action: str,
    codec: SchemaRegistryCodec,
) -> None:
    event = replace(role_change, action=action)
    topic, _ = KafkaEventRouter().route(event)
    data = await codec.encode(topic, event)
    decoded = await codec.decode(topic, data, type(event))
    assert decoded == event
    assert decoded.delivery == "resume"
    assert decoded.occurred_at is None
    assert decoded.effective_at == role_change.observed_at


async def test_late_join_and_reentry(
    member_exit: GuildMembershipRecordedIntegrationEvent,
    codec: SchemaRegistryCodec,
) -> None:
    discovered = replace(
        member_exit,
        action="discovered",
        source="reconciliation",
        delivery="import",
        membership_id=uuid4(),
        fact_id=uuid4(),
        observation_id=uuid4(),
        event_id=uuid4(),
        aggregate_version=4,
        stream_position=3,
        observed_at=member_exit.observed_at + timedelta(hours=5),
    )
    joined = replace(
        discovered,
        action="joined",
        revision=2,
        event_id=uuid4(),
        aggregate_version=5,
        stream_position=4,
        supporting_observation_ids=(uuid4(),),
        occurred_at=member_exit.observed_at + timedelta(hours=1),
    )
    for event in (discovered, joined):
        topic, _ = KafkaEventRouter().route(event)
        data = await codec.encode(topic, event)
        decoded = await codec.decode(topic, data, type(event))
        assert decoded == event
        assert decoded.membership_id != member_exit.membership_id
    assert joined.effective_at < discovered.effective_at
    assert joined.fact_id == discovered.fact_id


async def test_gap_recovery(
    recovery: tuple[CollectionCoverageChangedIntegrationEvent, ...],
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
) -> None:
    for event in recovery:
        topic, key = KafkaEventRouter().route(event)
        assert (topic, key) == ("discord.collector.coverage.v1", "11")
        data = await codec.encode(topic, event)
        decoded = await codec.decode(topic, data, type(event))
        message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
        assert incoming.to_event(message) == event
        with pytest.raises(IntegrationEventNotRegisteredException):
            outgoing.to_message(decoded)


@pytest.mark.parametrize(
    "field",
    [
        "observation_id",
        "observed_at",
        "delivery",
        "fact_id",
        "revision",
        "stream_position",
        "retracted",
    ],
)
def test_required_history_fields(
    member_exit: GuildMembershipRecordedIntegrationEvent,
    incoming: InboxEventMapper,
    field: str,
) -> None:
    message = incoming.to_message(member_exit, subscription=InboxSubscription.COMMAND)
    del message.payload[field]
    with pytest.raises(IntegrationEventConversionException):
        incoming.to_event(message)


def test_invalid_revision(
    member_exit: GuildMembershipRecordedIntegrationEvent, incoming: InboxEventMapper
) -> None:
    message = incoming.to_message(member_exit, subscription=InboxSubscription.COMMAND)
    message.payload["revision"] = 0
    with pytest.raises(IntegrationEventConversionException):
        incoming.to_event(message)
    for event in (
        replace(member_exit, stream_position=0),
        replace(member_exit, retracted=True),
        replace(
            member_exit,
            last_confirmed_at=member_exit.observed_at,
            first_conflicting_at=member_exit.observed_at - timedelta(seconds=1),
        ),
    ):
        with pytest.raises(IntegrationEventConversionException):
            incoming.to_message(event, subscription=InboxSubscription.COMMAND)

    correction = replace(
        member_exit,
        event_id=uuid4(),
        revision=2,
        retracted=True,
        aggregate_version=4,
        stream_position=3,
    )
    assert (
        incoming.to_event(
            incoming.to_message(correction, subscription=InboxSubscription.COMMAND)
        )
        == correction
    )


def test_restored_requires_closed_gap(
    recovery: tuple[CollectionCoverageChangedIntegrationEvent, ...],
    incoming: InboxEventMapper,
) -> None:
    partial = recovery[1]
    gap = partial.gap
    assert gap is not None
    for invalid in (
        replace(gap, status="restored"),
        replace(gap, remaining=()),
        replace(gap, remaining=gap.remaining[::-1]),
        replace(gap, remaining=(replace(gap.remaining[0], end_at=None),)),
    ):
        with pytest.raises(IntegrationEventConversionException):
            incoming.to_message(
                replace(partial, gap=invalid), subscription=InboxSubscription.COMMAND
            )
