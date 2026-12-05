from dataclasses import (
    dataclass,
    field,
)
from datetime import datetime

from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.aggregates.voice.exception import (
    ConnectedVoiceFlagsRequiredException,
    EventTypeIsntBelongToVoiceException,
    UnsupportedVoiceEventException,
    VoiceObrevationDifferentStreamException,
    VoicesChannelDiscordIdCannotBeNoneException,
)
from src.domain.event.base import DomainEvent
from src.domain.event.voice import (
    ConnectedVoiceStateRecordedDomainEvent,
    VoiceChannelJoinedDomainEvent,
    VoiceChannelLeftDomainEvent,
    VoiceChannelMovedDomainEvent,
    VoiceChannelObservationInterruptedDomainEvent,
    VoiceDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoicePresenceDiscoveredDomainEvent,
    VoicePresenceReconciledDomainEvent,
    VoiceStateRecordedDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import (
    VoiceEventContext,
    VoiceFlagsValue,
)


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceAggregate(ActivityAggregate):
    stream_name = "member-voice-presence"

    channel_discord_id: ChannelDiscordIdValue | None = field(
        default=None,
        init=False,
    )
    flags: VoiceFlagsValue = field(
        default_factory=VoiceFlagsValue, 
        init=False,
    )
    interrupted: bool = field(default=False, init=False)
    _observed: bool = field(default=False, init=False)
    _stream_key: tuple[GuildDiscordIdValue, UserDiscordIdValue] | None = field(
        default=None,
        init=False
    )

    def observe(
        self,
        *,
        guild_discord_id: GuildDiscordIdValue,
        user_discord_id: UserDiscordIdValue,
        channel_discord_id: ChannelDiscordIdValue | None,
        observed_at: datetime,
        flags: VoiceFlagsValue | None = None,
        snapshot: bool = False,
    ) -> None:
        self._check_member(
            user_discord_id=user_discord_id,
            guild_discord_id=guild_discord_id,
        )
        
        context: VoiceEventContext = {
            "aggregate_id": self.id,
            "guild_discord_id": guild_discord_id,
            "user_discord_id": user_discord_id,
            "observed_at": observed_at,
        }
        if flags is None:
            if channel_discord_id is not None:
                raise ConnectedVoiceFlagsRequiredException()
        
            flags = VoiceFlagsValue()

        event: VoiceDomainEvent
        previous: ChannelDiscordIdValue | None = self.channel_discord_id

        if self.interrupted:
            event = VoicePresenceReconciledDomainEvent(
                **context,
                channel_discord_id=channel_discord_id, 
                voice_flags=flags,
            )

        elif snapshot and not self._observed:
             event = VoicePresenceDiscoveredDomainEvent(
                **context, 
                channel_discord_id=channel_discord_id, 
                voice_flags=flags
            )
            
        elif channel_discord_id is None:
            if previous is None:
                return

            event = VoiceChannelLeftDomainEvent(
                **context, 
                previous_channel_discord_id=previous,
            )

        elif previous is None:
            event = VoiceChannelJoinedDomainEvent(
                **context, 
                channel_discord_id=channel_discord_id, 
                voice_flags=flags,
            )
       
        elif channel_discord_id != previous:
            event = VoiceChannelMovedDomainEvent(
                **context,
                channel_discord_id=channel_discord_id,
                voice_flags=flags,
                previous_channel_discord_id=previous,
            )
            
        elif flags != self.flags:
            event = VoiceFlagsChangedDomainEvent(
                **context, 
                channel_discord_id=channel_discord_id, 
                voice_flags=flags,
            )
            
        else:
            return
        
        self._apply(event)

    def interrupt(
        self, 
        guild_discord_id: GuildDiscordIdValue, 
        user_discord_id: UserDiscordIdValue, 
        observed_at: datetime
    ) -> None:
        self._check_member(
            user_discord_id=user_discord_id,
            guild_discord_id=guild_discord_id,
        )
        
        if self.interrupted:
            return

        if self.channel_discord_id:
            event = VoiceChannelObservationInterruptedDomainEvent(
                aggregate_id=self.id,
                guild_discord_id=guild_discord_id,
                user_discord_id=user_discord_id,
                observed_at=observed_at,
                previous_channel_discord_id=self.channel_discord_id,
            )

            self._apply(event=event)

        else:
            raise VoicesChannelDiscordIdCannotBeNoneException()

    def _check_member(
        self,
        guild_discord_id: GuildDiscordIdValue,
        user_discord_id: UserDiscordIdValue,
    ) -> None:
        key = (guild_discord_id, user_discord_id)
        
        if (
            self._stream_key is not None 
            and self._stream_key != key
        ):
            raise VoiceObrevationDifferentStreamException()
    
    def _when(self, event: DomainEvent) -> None:
        if not isinstance(event, VoiceDomainEvent):
            raise EventTypeIsntBelongToVoiceException()

        self._check_stream(event=event)
        self._check_member(
            user_discord_id=event.user_discord_id,
            guild_discord_id=event.guild_discord_id,
        )

        match event:
            case VoiceStateRecordedDomainEvent():
                self.channel_discord_id = event.channel_discord_id
                if event.channel_discord_id is not None:
                    self.flags = event.voice_flags

                else:
                    self.flags = VoiceFlagsValue()

                self.interrupted = False

            case ConnectedVoiceStateRecordedDomainEvent():
                self.channel_discord_id = event.channel_discord_id
                self.flags = event.voice_flags
                self.interrupted = False
            
            case VoiceChannelLeftDomainEvent():
                self.channel_discord_id = None
                self.flags = VoiceFlagsValue()
                self.interrupted = isinstance(
                    event, 
                    VoiceChannelObservationInterruptedDomainEvent,
                )
            
            case VoiceChannelObservationInterruptedDomainEvent():
                self.channel_discord_id = None
                self.flags = VoiceFlagsValue()
                self.interrupted = isinstance(
                    event, 
                    VoiceChannelObservationInterruptedDomainEvent,
                )
            
            case _:
                raise UnsupportedVoiceEventException(event=event)

        self._stream_key = (event.guild_discord_id, event.user_discord_id)
        self._observed = True