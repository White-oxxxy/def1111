from dataclasses import (
    dataclass,
    field,
)

from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.aggregates.reaction.exception import (
    EventTypeIsntBelongToReactionException,
    ReactionsBelongsToDifferentMessageException,
    UnsupportedReactionEventException,
)
from src.domain.event.base import DomainEvent
from src.domain.event.reaction import (
    EmojiReactionsClearedDomainEvent,
    MessageReactionClosedDomainEvent,
    ReactionAddedDomainEvent,
    ReactionDomainEvent,
    ReactionRemovedDomainEvent,
    ReactionsClearedDomainEvent,
    ReactionStateSnapshotRecordedDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.reaction.base import (
    ReactionKeyValue,
    ReactionStreamKey,
)


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageReactionAggregate(ActivityAggregate):
    stream_name = "message-reactions"

    _stream_key: ReactionStreamKey | None = field(default=None, init=False)
    _active: set[ReactionKeyValue] = field(default_factory=set, init=False)
    closed: bool = field(default=False, init=False)

    @property
    def channel_discord_id(self) -> ChannelDiscordIdValue | None:
        return self._stream_key[1] if self._stream_key is not None else None

    @property
    def active(self) -> frozenset[ReactionKeyValue]:
        active = frozenset(self._active)

        return active

    def observe(
        self,
        event: ReactionDomainEvent,
    ) -> None:
        self._validate_event(event=event)

        if not self.closed:
            self._apply(event=event)

    def _validate_event(
        self, 
        event: ReactionDomainEvent,
    ) -> ReactionStreamKey:
        self._check_stream(event=event)
    
        key = (
            event.guild_discord_id,
            event.channel_discord_id,
            event.message_discord_id,
        )
        
        if (
            self._stream_key is not None 
            and self._stream_key != key
        ):
            raise ReactionsBelongsToDifferentMessageException()
    
        return key
    
    def _when(
        self,
        event: DomainEvent,
    ) -> None:
        if not isinstance(event, ReactionDomainEvent):
            raise EventTypeIsntBelongToReactionException()

        key: ReactionStreamKey = self._validate_event(event=event)

        match event:
            case ReactionAddedDomainEvent():
                self._active.add(event.reaction)
                
            case ReactionRemovedDomainEvent():
                self._active.discard(event.reaction)
                
            case ReactionsClearedDomainEvent():
                self._active.clear()
                
            case ReactionStateSnapshotRecordedDomainEvent():
                self._active = set(event.reactions)
                
            case EmojiReactionsClearedDomainEvent():
                self._active = {
                    reaction
                    for reaction in self._active
                    if reaction.emoji_key != event.emoji
                }
                  
            case MessageReactionClosedDomainEvent():
                self._active.clear()
                self.closed = True

            case _:
                raise UnsupportedReactionEventException(event=event)
        
        self._stream_key = key