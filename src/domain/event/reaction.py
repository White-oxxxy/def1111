from dataclasses import dataclass

from src.domain.event.activity import ActivityDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    ReactionKeyValue,
)
from src.domain.values.user import UserDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class ReactionDomainEvent(ActivityDomainEvent):
    message_discord_id: MessageDiscordIdValue
    channel_discord_id: ChannelDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class ReactionAddedDomainEvent(ReactionDomainEvent):
    event_name = "analytics.reaction.added"
    reaction: ReactionKeyValue
    message_author_discord_id: UserDiscordIdValue | None = None


@dataclass(
    kw_only=True,
    slots=True,
)
class ReactionRemovedDomainEvent(ReactionDomainEvent):
    event_name = "analytics.reaction.removed"
    reaction: ReactionKeyValue


@dataclass(
    kw_only=True,
    slots=True,
)
class ReactionsClearedDomainEvent(ReactionDomainEvent):
    event_name = "analytics.reaction.cleared"


@dataclass(
    kw_only=True,
    slots=True,
)
class EmojiReactionsClearedDomainEvent(ReactionDomainEvent):
    event_name = "analytics.reaction.emoji_cleared"
    emoji: EmojiKeyValue


@dataclass(
    kw_only=True,
    slots=True,
)
class ReactionStateSnapshotRecordedDomainEvent(ReactionDomainEvent):
    event_name = "analytics.reaction.snapshot_recorded"
    reactions: frozenset[ReactionKeyValue]


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageReactionClosedDomainEvent(ReactionDomainEvent):
    event_name = "analytics.reaction.message_closed"
