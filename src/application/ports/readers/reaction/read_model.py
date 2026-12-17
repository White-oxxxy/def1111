from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.values.reaction.base import EmojiKind, ReactionType


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionEvent:
    event_id: UUID
    guild_id: str
    channel_id: str
    message_id: str
    action: str
    effective_at: datetime
    actor_id: str | None = None
    emoji_kind: EmojiKind | None = None
    emoji_value: str | None = None
    reaction_type: ReactionType | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ActiveReaction:
    user_id: str
    emoji_kind: EmojiKind
    emoji_value: str
    reaction_type: ReactionType


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageReactions:
    guild_id: str
    channel_id: str
    message_id: str
    closed: bool
    reactions: tuple[ActiveReaction, ...]
