from dataclasses import dataclass
from typing import Literal

from src.infra.adapters.message_broker.integration_events.activity import (
    ActivityIntegrationEvent,
)


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class EmojiKey:
    kind: Literal["custom", "unicode"]
    value: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ReactionKey:
    user_discord_id: str
    emoji_key: EmojiKey
    reaction_type: Literal["normal", "burst"]


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ReactionIntegrationEvent(ActivityIntegrationEvent):
    aggregate_type: Literal["MessageReactions"] = "MessageReactions"
    message_discord_id: str
    channel_discord_id: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ReactionAddedIntegrationEvent(ReactionIntegrationEvent):
    event_type: Literal["analytics.reaction.added"] = "analytics.reaction.added"
    reaction: ReactionKey
    message_author_discord_id: str | None = None


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ReactionRemovedIntegrationEvent(ReactionIntegrationEvent):
    event_type: Literal["analytics.reaction.removed"] = "analytics.reaction.removed"
    reaction: ReactionKey


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ReactionsClearedIntegrationEvent(ReactionIntegrationEvent):
    event_type: Literal["analytics.reaction.cleared"] = "analytics.reaction.cleared"


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class EmojiReactionsClearedIntegrationEvent(ReactionIntegrationEvent):
    event_type: Literal["analytics.reaction.emoji_cleared"] = (
        "analytics.reaction.emoji_cleared"
    )
    emoji: EmojiKey


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ReactionStateSnapshotRecordedIntegrationEvent(ReactionIntegrationEvent):
    event_type: Literal["analytics.reaction.snapshot_recorded"] = (
        "analytics.reaction.snapshot_recorded"
    )
    reactions: tuple[ReactionKey, ...]


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageReactionClosedIntegrationEvent(ReactionIntegrationEvent):
    event_type: Literal["analytics.reaction.message_closed"] = (
        "analytics.reaction.message_closed"
    )
