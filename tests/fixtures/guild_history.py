from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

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
    HistoryGap,
    HistoryGapInterval,
)


@pytest.fixture
def member_exit(
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
) -> GuildMembershipRecordedIntegrationEvent:
    return GuildMembershipRecordedIntegrationEvent(
        aggregate_id=member_snapshot.aggregate_id,
        aggregate_version=3,
        guild_id=member_snapshot.guild_id,
        user_id=member_snapshot.user_id,
        membership_id=member_snapshot.membership_id,
        fact_id=uuid4(),
        revision=1,
        stream_position=2,
        observation_id=uuid4(),
        source="gateway",
        delivery="live",
        action="left",
        retracted=False,
        observed_at=datetime(2026, 12, 3, 0, 1, tzinfo=UTC),
        accurate_at=datetime(2026, 12, 4, tzinfo=UTC),
    )


@pytest.fixture
def corrected_exit(
    member_exit: GuildMembershipRecordedIntegrationEvent,
) -> GuildMembershipRecordedIntegrationEvent:
    return replace(
        member_exit,
        event_id=uuid4(),
        revision=2,
        aggregate_version=4,
        stream_position=3,
        occurred_at=member_exit.observed_at - timedelta(minutes=2),
        supporting_observation_ids=(uuid4(),),
        accurate_at=member_exit.accurate_at + timedelta(days=1),
    )


@pytest.fixture
def role_change(
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
) -> GuildMemberRoleRecordedIntegrationEvent:
    return GuildMemberRoleRecordedIntegrationEvent(
        aggregate_id=member_snapshot.aggregate_id,
        aggregate_version=2,
        guild_id=member_snapshot.guild_id,
        user_id=member_snapshot.user_id,
        membership_id=member_snapshot.membership_id,
        role_id="33",
        fact_id=uuid4(),
        revision=1,
        stream_position=1,
        observation_id=uuid4(),
        source="gateway",
        delivery="resume",
        action="removed",
        retracted=False,
        observed_at=member_snapshot.valid_from + timedelta(hours=2),
        last_confirmed_at=member_snapshot.valid_from,
        first_conflicting_at=member_snapshot.valid_from + timedelta(hours=2),
    )


@pytest.fixture
def recovery() -> tuple[CollectionCoverageChangedIntegrationEvent, ...]:
    start = datetime(2026, 12, 1, tzinfo=UTC)
    resume = start + timedelta(hours=2)
    gap = HistoryGap(
        gap_id=uuid4(),
        reason="gateway_disconnect",
        status="open",
        opened_at=start,
        remaining=(HistoryGapInterval(start_at=start),),
    )
    opened = CollectionCoverageChangedIntegrationEvent(
        aggregate_id=str(uuid4()),
        aggregate_version=1,
        guild_id="11",
        activity_family="member_roles",
        stream_position=0,
        tracking_started_at=start,
        checked_through_at=start,
        gap=gap,
    )
    partial = replace(
        opened,
        event_id=uuid4(),
        aggregate_version=2,
        stream_position=2**40,
        checked_through_at=resume,
        gap=replace(
            gap,
            status="partial",
            resumed_at=resume,
            remaining=(
                HistoryGapInterval(
                    start_at=start, end_at=start + timedelta(minutes=10)
                ),
                HistoryGapInterval(
                    start_at=resume - timedelta(minutes=20), end_at=resume
                ),
            ),
        ),
    )
    restored = replace(
        partial,
        event_id=uuid4(),
        aggregate_version=3,
        gap=replace(gap, status="restored", resumed_at=resume, remaining=()),
    )
    return opened, partial, restored


@pytest.fixture
def checkpoint(
    corrected_exit: GuildMembershipRecordedIntegrationEvent,
) -> GuildHistoryCoverageChangedIntegrationEvent:
    return GuildHistoryCoverageChangedIntegrationEvent(
        aggregate_id=str(uuid4()),
        aggregate_version=1,
        guild_id=corrected_exit.guild_id,
        activity_family="membership",
        stream_position=corrected_exit.stream_position,
        tracking_started_at=datetime(2026, 12, 1, tzinfo=UTC),
        checked_through_at=corrected_exit.accurate_at,
    )
