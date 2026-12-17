from dataclasses import dataclass

from src.application.command.observation import (
    ObservationCommand,
    ObservationHandler,
    valid_id,
)
from src.application.command.voice.exception import CommandHandlerVoiceException
from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.event_store.base import AggregateType, StreamKey
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceStateCommand(ObservationCommand):
    user_id: str
    channel_id: str | None = None
    flags: VoiceFlagsValue | None = None

    def _validate_state(self, error: type[CommandHandlerVoiceException]) -> None:
        self._validate_observation(error, self.user_id)
        if self.channel_id is not None and (
            not valid_id(self.channel_id) or self.flags is None
        ):
            raise error()

        if self.flags is not None and (
            not isinstance(self.flags, VoiceFlagsValue)
            or not all(
                isinstance(value, bool)
                for value in (
                    self.flags.muted,
                    self.flags.deafened,
                    self.flags.self_muted,
                    self.flags.self_deafened,
                    self.flags.suppressed,
                )
            )
        ):
            raise error()


@dataclass(
    slots=True,
    kw_only=True,
)
class VoiceStateHandler[T: VoiceStateCommand](ObservationHandler[T]):
    async def _observe_state(self, command: T, *, snapshot: bool) -> bool:
        key = StreamKey(
            aggregate_type=AggregateType.VOICE,
            guild_id=command.guild_id,
            entity_id=command.user_id,
        )
        voice = await self._load(key, VoiceAggregate)
        voice.observe(
            guild_discord_id=GuildDiscordIdValue(command.guild_id),
            user_discord_id=UserDiscordIdValue(command.user_id),
            channel_discord_id=(
                ChannelDiscordIdValue(command.channel_id)
                if command.channel_id is not None
                else None
            ),
            observed_at=command.observed_at,
            flags=command.flags,
            snapshot=snapshot,
        )

        return await self._save_and_publish(command.observation_id, voice)
