from datetime import datetime
from typing import TYPE_CHECKING, TypedDict

from src.domain.aggregates.voice.exception import ConnectedVoiceFlagsRequiredException
from src.domain.event.voice import (
    VoiceChannelJoinedDomainEvent,
    VoiceChannelLeftDomainEvent,
    VoiceChannelMovedDomainEvent,
    VoiceDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoicePresenceDiscoveredDomainEvent,
    VoicePresenceReconciledDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue

if TYPE_CHECKING:
    from src.domain.aggregates.voice.base import VoiceAggregate


class VoiceEventContext(TypedDict):
    aggregate_id: EntityIdValue
    guild_discord_id: GuildDiscordIdValue
    user_discord_id: UserDiscordIdValue
    observed_at: datetime


class VoiceEventFactory:
    @staticmethod
    def from_observation(
        voice: VoiceAggregate,
        *,
        guild_discord_id: GuildDiscordIdValue,
        user_discord_id: UserDiscordIdValue,
        channel_discord_id: ChannelDiscordIdValue | None,
        observed_at: datetime,
        flags: VoiceFlagsValue | None,
        first_snapshot: bool,
    ) -> VoiceDomainEvent | None:
        context: VoiceEventContext = {
            "aggregate_id": voice.id,
            "guild_discord_id": guild_discord_id,
            "user_discord_id": user_discord_id,
            "observed_at": observed_at,
        }
        if flags is None:
            if channel_discord_id is not None:
                raise ConnectedVoiceFlagsRequiredException()

            flags = VoiceFlagsValue()

        previous: ChannelDiscordIdValue | None = voice.channel_discord_id

        if voice.interrupted:
            return VoicePresenceReconciledDomainEvent(
                **context,
                channel_discord_id=channel_discord_id,
                voice_flags=flags,
            )

        if first_snapshot:
            return VoicePresenceDiscoveredDomainEvent(
                **context, channel_discord_id=channel_discord_id, voice_flags=flags
            )

        if channel_discord_id is None:
            if previous is None:
                return None

            return VoiceChannelLeftDomainEvent(
                **context,
                previous_channel_discord_id=previous,
            )

        if previous is None:
            return VoiceChannelJoinedDomainEvent(
                **context,
                channel_discord_id=channel_discord_id,
                voice_flags=flags,
            )

        if channel_discord_id != previous:
            return VoiceChannelMovedDomainEvent(
                **context,
                channel_discord_id=channel_discord_id,
                voice_flags=flags,
                previous_channel_discord_id=previous,
            )

        if flags != voice.flags:
            return VoiceFlagsChangedDomainEvent(
                **context,
                channel_discord_id=channel_discord_id,
                voice_flags=flags,
            )
        return None
