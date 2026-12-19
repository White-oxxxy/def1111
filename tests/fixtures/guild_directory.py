from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.infra.adapters.message_broker.integration_events.discord_profile import (
    DiscordProfileSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_directory import (
    GuildDirectoryIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_member import (
    GuildMemberRoles,
    GuildMembershipEndedIntegrationEvent,
    GuildMemberSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_member_sync import (
    GuildMemberSyncCompletedIntegrationEvent,
    GuildMemberSyncFailedIntegrationEvent,
    GuildMemberSyncStartedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_role import (
    GuildRoleDeletedIntegrationEvent,
    GuildRoleSnapshotIntegrationEvent,
)


@pytest.fixture
def member_snapshot() -> GuildMemberSnapshotIntegrationEvent:
    return GuildMemberSnapshotIntegrationEvent(
        aggregate_id=str(uuid4()),
        aggregate_version=1,
        guild_id="11",
        user_id="22",
        membership_id=uuid4(),
        valid_from=datetime(2026, 12, 1, tzinfo=UTC),
        nickname="Участник",
        avatar_hash="guild-avatar",
        banner_hash="guild-banner",
        roles=GuildMemberRoles(role_ids=("33", "44")),
    )


@pytest.fixture
def profile_snapshot() -> DiscordProfileSnapshotIntegrationEvent:
    return DiscordProfileSnapshotIntegrationEvent(
        aggregate_id=str(uuid4()),
        aggregate_version=1,
        user_id="22",
        valid_from=datetime(2026, 12, 1, tzinfo=UTC),
        username="user",
        global_name="Автор",
        avatar_hash="global-avatar",
        is_bot=False,
        banner_hash="global-banner",
    )


@pytest.fixture
def role_events() -> tuple[
    GuildRoleSnapshotIntegrationEvent, GuildRoleDeletedIntegrationEvent
]:
    role = GuildRoleSnapshotIntegrationEvent(
        aggregate_id=str(uuid4()),
        aggregate_version=1,
        guild_id="11",
        role_id="33",
        valid_from=datetime(2026, 12, 1, tzinfo=UTC),
        name="Участники",
        position=0,
    )
    deleted = GuildRoleDeletedIntegrationEvent(
        aggregate_id=role.aggregate_id,
        aggregate_version=2,
        guild_id=role.guild_id,
        role_id=role.role_id,
        valid_from=role.valid_from + timedelta(days=1),
    )
    return role, deleted


@pytest.fixture(params=["completed", "failed", "reconciliation"])
def member_events(
    request: pytest.FixtureRequest, member_snapshot: GuildMemberSnapshotIntegrationEvent
) -> tuple[GuildDirectoryIntegrationEvent, ...]:
    member = member_snapshot
    sync_id = uuid4()
    started = GuildMemberSyncStartedIntegrationEvent(
        aggregate_id=str(sync_id),
        aggregate_version=1,
        guild_id=member.guild_id,
        started_at=member.valid_from + timedelta(days=1),
    )
    finished_at = started.started_at + timedelta(minutes=1)
    if request.param == "failed":
        failed = GuildMemberSyncFailedIntegrationEvent(
            aggregate_id=started.aggregate_id,
            aggregate_version=2,
            guild_id=member.guild_id,
            finished_at=finished_at,
            failure_code="missing_intent",
        )
        return member, started, failed

    missing = request.param == "reconciliation"
    completed = GuildMemberSyncCompletedIntegrationEvent(
        aggregate_id=started.aggregate_id,
        aggregate_version=2,
        guild_id=member.guild_id,
        finished_at=finished_at,
        member_count=0 if missing else 1,
    )
    ended = GuildMembershipEndedIntegrationEvent(
        aggregate_id=member.aggregate_id,
        aggregate_version=2,
        guild_id=member.guild_id,
        user_id=member.user_id,
        membership_id=member.membership_id,
        end_observed_at=finished_at if missing else finished_at + timedelta(hours=1),
        end_reason="reconciliation" if missing else "gateway",
        sync_id=sync_id if missing else None,
    )
    if missing:
        return member, started, ended, completed

    imported = replace(member, sync_id=sync_id, valid_from=started.started_at)
    rejoined_at = finished_at + timedelta(days=1)
    rejoined = replace(
        member,
        event_id=uuid4(),
        aggregate_version=3,
        membership_id=uuid4(),
        valid_from=rejoined_at,
        joined_at=rejoined_at,
        roles=GuildMemberRoles(role_ids=()),
    )
    return started, imported, completed, ended, rejoined
