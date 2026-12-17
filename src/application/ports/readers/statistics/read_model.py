from dataclasses import dataclass
from datetime import datetime, timedelta

from src.domain.values.reaction.base import EmojiKind


@dataclass(frozen=True, slots=True, kw_only=True)
class ParticipantStatistics:
    user_id: str
    messages: int
    reaction_additions: int
    voice_duration: timedelta


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiStatistics:
    emoji_kind: EmojiKind
    emoji_value: str
    additions: int
    unique_users: int
    normal: int
    burst: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ActivityStatistics:
    data_as_of: datetime
    messages: int
    unique_authors: int
    reaction_additions: int
    unique_reactors: int
    voice_duration: timedelta
    voice_occupied: timedelta
    peak_online: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MemberChannelStatistics:
    channel_id: str
    messages: int
    reaction_additions: int
    voice_duration: timedelta
    top_emojis: tuple[EmojiStatistics, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class MemberStatistics:
    user_id: str
    data_as_of: datetime
    channels: tuple[MemberChannelStatistics, ...]
    top_emojis: tuple[EmojiStatistics, ...]
