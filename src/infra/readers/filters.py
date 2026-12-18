from datetime import UTC, datetime
from typing import Any

from src.application.ports.readers.query import AnalyticsScope, PageCursor, PeriodQuery
from src.infra.adapters.elasticsearch.exception import ElasticsearchException

type Filter = dict[str, Any]


def scope_filters(scope: AnalyticsScope, *, messages: bool = False) -> list[Filter]:
    guild = "guild_discord_id" if messages else "guild_id"
    channel = "channel_discord_id" if messages else "channel_id"
    filters: list[Filter] = [{"term": {guild: scope.guild_discord_id}}]

    if scope.channel_discord_ids is not None:
        filters.append({"terms": {channel: list(scope.channel_discord_ids)}})

    return filters


def terms(**values: str | None) -> list[Filter]:
    return [
        {"term": {key: value}} for key, value in values.items() if value is not None
    ]


def period(field: str, query: PeriodQuery) -> Filter:
    return {
        "range": {
            field: {
                "gte": query.start.astimezone(UTC).isoformat(),
                "lt": query.end.astimezone(UTC).isoformat(),
            }
        }
    }


def missing(field: str) -> Filter:
    return {"bool": {"must_not": [{"exists": {"field": field}}]}}


def any_of(*filters: Filter) -> Filter:
    return {"bool": {"should": list(filters), "minimum_should_match": 1}}


def overlap(
    start: datetime,
    end: datetime,
    *,
    start_field: str = "start_at",
    end_field: str = "end_at",
) -> Filter:
    return {
        "bool": {
            "filter": [
                {"range": {start_field: {"lt": end.astimezone(UTC).isoformat()}}},
                any_of(
                    missing(end_field),
                    {"range": {end_field: {"gt": start.astimezone(UTC).isoformat()}}},
                ),
            ]
        }
    }


def search_after(cursor: PageCursor | None) -> list[int | str] | None:
    if cursor is None:
        return None

    return [cursor.timestamp_ns, cursor.document_id]


def cursor_values(hit: dict[str, Any]) -> tuple[int, str]:
    match hit.get("sort"):
        case [int() as timestamp, str() as identity] if type(timestamp) is int:
            return timestamp, identity
        case _:
            raise ElasticsearchException()


def page_cursor(hit: dict[str, Any]) -> PageCursor:
    timestamp, identity = cursor_values(hit)

    return PageCursor(timestamp_ns=timestamp, document_id=identity)
