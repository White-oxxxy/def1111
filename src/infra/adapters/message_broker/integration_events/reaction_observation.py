from dataclasses import dataclass
from typing import Literal

from src.infra.adapters.message_broker.integration_events.discord import (
    DiscordObservation,
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObservedEmoji:
    kind: Literal["custom", "unicode"]
    value: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObservedReaction:
    user_id: str
    emoji_key: ObservedEmoji
    reaction_type: Literal["normal", "burst"]


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionObservation(DiscordObservation):
    channel_id: str
    message_id: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionAdditionObservedIntegrationEvent(ReactionObservation):
    event_type: Literal["reaction.added"] = "reaction.added"
    source: Literal["gateway"]
    reaction: ObservedReaction
    message_author_id: str | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionRemovalObservedIntegrationEvent(ReactionObservation):
    event_type: Literal["reaction.removed"] = "reaction.removed"
    source: Literal["gateway"]
    reaction: ObservedReaction


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionClearObservedIntegrationEvent(ReactionObservation):
    event_type: Literal["reaction.cleared"] = "reaction.cleared"
    source: Literal["gateway"]


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class EmojiReactionClearObservedIntegrationEvent(ReactionObservation):
    event_type: Literal["reaction.emoji_cleared"] = "reaction.emoji_cleared"
    source: Literal["gateway"]
    emoji_key: ObservedEmoji


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionSnapshotObservedIntegrationEvent(ReactionObservation):
    event_type: Literal["reaction.snapshot"] = "reaction.snapshot"
    source: Literal["reconciliation"]
    reactions: tuple[ObservedReaction, ...]
    complete: bool
