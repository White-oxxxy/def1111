from dataclasses import dataclass
from enum import StrEnum

from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex


class AnalyticsIndex(StrEnum):
    ACTIVITY = "activity-timeline"
    MEDIA = "media-gallery"
    REACTION_HISTORY = "reaction-history"
    ACTIVE_REACTIONS = "active-reactions"
    VOICE_SESSIONS = "voice-sessions"
    VOICE_SEGMENTS = "voice-state-segments"
    STAGE = "stage-instances"

    def index_name(self, prefix: str) -> ElasticsearchIndex:
        return ElasticsearchIndex(f"{prefix}-{self.value}-v1")


def _fields(field_type: str, *names: str) -> dict[str, object]:
    return {name: {"type": field_type} for name in names}


def _keywords(*names: str) -> dict[str, object]:
    return _fields("keyword", *names)


def _dates(*names: str) -> dict[str, object]:
    return _fields("date_nanos", *names)


def _nested(*names: str) -> dict[str, object]:
    return {"type": "nested", "properties": _keywords(*names)}


_PROPERTIES: dict[AnalyticsIndex, dict[str, object]] = {
    AnalyticsIndex.ACTIVITY: {
        **_keywords("event_id", "event_type", "message_id", "webhook_id"),
        **_dates("observed_at", "occurred_at", "effective_at"),
        "participants": _nested("role", "user_id"),
    },
    AnalyticsIndex.MEDIA: {
        **_keywords("message_id", "author_id"),
        **_dates("sent_at"),
        "deleted": {"type": "boolean"},
        "media": _nested("media_id", "source", "kind", "file_id"),
    },
    AnalyticsIndex.REACTION_HISTORY: {
        **_keywords("event_id", "message_id", "action", "actor_id"),
        **_keywords("emoji_kind", "emoji_value", "reaction_type"),
        **_dates("effective_at"),
    },
    AnalyticsIndex.ACTIVE_REACTIONS: {
        **_keywords("message_id"),
        "closed": {"type": "boolean"},
        "reactions": _nested("user_id", "emoji_kind", "emoji_value", "reaction_type"),
    },
    AnalyticsIndex.VOICE_SESSIONS: {
        **_keywords(
            "start_event_id", "end_event_id", "user_id", "start_reason", "end_reason"
        ),
        **_dates("start_at", "end_at"),
    },
    AnalyticsIndex.VOICE_SEGMENTS: {
        **_keywords("session_start_event_id", "segment_event_id", "user_id"),
        **_dates("start_at", "end_at"),
        "flags": {
            "properties": _fields(
                "boolean",
                "muted",
                "deafened",
                "self_muted",
                "self_deafened",
                "suppressed",
            ),
        },
    },
    AnalyticsIndex.STAGE: {
        **_keywords("aggregate_id", "stage_instance_id"),
        **_dates("discovered_at", "started_at", "ended_at"),
        "topic": {"type": "text", "index": False},
    },
}


def index_mapping(index: AnalyticsIndex) -> dict[str, object]:
    return {
        "dynamic": "strict",
        "properties": {
            **_keywords("guild_id", "channel_id"),
            **_PROPERTIES[index],
        },
    }


@dataclass(frozen=True, slots=True)
class AnalyticsIndices:
    prefix: str

    def __getitem__(self, index: AnalyticsIndex) -> ElasticsearchIndex:
        return index.index_name(self.prefix)
