from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from dishka import AsyncContainer

from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.ports.readers.message_feed.read_model import MessageReadModel
from src.application.ports.readers.reaction.projection_writer import (
    ReactionProjectionWriter,
)
from src.application.ports.readers.reaction.read_model import ReactionEvent
from src.application.ports.readers.statistics.query import (
    EmojiTopQuery,
    MemberStatisticsQuery,
    ParticipantRankingQuery,
    RankingMetric,
    StatisticsQuery,
)
from src.application.ports.readers.statistics.reader import (
    EmojiTopReader,
    ParticipantRankingReader,
    StatisticsReader,
)
from src.application.ports.readers.voice_activity.projection_writer import (
    VoiceActivityProjectionWriter,
)
from src.application.ports.readers.voice_activity.read_model import VoiceSession
from src.domain.values.reaction.base import EmojiKind, ReactionType
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex
from src.infra.readers.statistics import aggregations


async def test_exact_statistics_across_channels(
    readers: AsyncContainer,
    refresh: Callable[[], Awaitable[None]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(aggregations, "_BUCKET_SIZE", 1)
    start = datetime(2026, 1, 1, tzinfo=UTC, microsecond=123456)
    minute = timedelta(minutes=1)
    end = start + 15 * minute
    cutoff = start + 10 * minute
    messages = await readers.get(MessageProjectionWriter)
    reactions = await readers.get(ReactionProjectionWriter)
    voice = await readers.get(VoiceActivityProjectionWriter)

    message = MessageReadModel(
        guild_discord_id="g",
        channel_discord_id="a",
        message_discord_id="1",
        aggregate_version=1,
        author_discord_id="u1",
        message_type=0,
        author_is_bot=False,
        sent_at=start,
    )
    for item in (
        message,
        replace(message, message_discord_id="2", channel_discord_id="b", deleted=True),
        replace(
            message,
            message_discord_id="3",
            author_discord_id="u2",
            message_type=7,
            author_is_bot=True,
        ),
        replace(
            message,
            message_discord_id="4",
            author_discord_id=None,
            author_is_bot=None,
            webhook_discord_id="wh",
        ),
        replace(message, message_discord_id="5", sent_at=cutoff),
        replace(message, message_discord_id="6", sent_at=None),
        replace(message, message_discord_id="7", channel_discord_id="other"),
        replace(message, guild_discord_id="other"),
    ):
        await messages.save(item)

    reaction = ReactionEvent(
        event_id=uuid4(),
        guild_id="g",
        channel_id="a",
        message_id="1",
        actor_id="u1",
        action="ADD",
        effective_at=start,
        emoji_kind=EmojiKind.CUSTOM,
        emoji_value="100",
        reaction_type=ReactionType.NORMAL,
    )
    for event in (
        reaction,
        replace(reaction, channel_id="b", reaction_type=ReactionType.BURST),
        replace(reaction, actor_id="u2"),
        replace(
            reaction, actor_id="u2", emoji_kind=EmojiKind.UNICODE, emoji_value="👍"
        ),
        replace(reaction, action="REMOVE"),
        replace(reaction, action="SNAPSHOT"),
        replace(reaction, action="CLEAR_ALL"),
        replace(reaction, guild_id="other"),
        replace(reaction, channel_id="other"),
        replace(reaction, effective_at=cutoff),
    ):
        await reactions.save_history(replace(event, event_id=uuid4()), version=1)

    session = VoiceSession(
        start_event_id=uuid4(),
        guild_id="g",
        channel_id="a",
        user_id="u1",
        start_at=start - minute,
        start_reason="joined",
        end_at=start + minute * 5,
    )
    for interval in (
        session,
        replace(session, start_at=start + minute * 5, end_at=None, channel_id="b"),
        replace(session, user_id="u2", start_at=start, end_at=end),
        replace(session, user_id="u3", end_at=start),
        replace(session, user_id="u3", start_at=cutoff, end_at=None),
        replace(session, user_id="u4", channel_id="other"),
        replace(session, guild_id="other"),
    ):
        await voice.save_session(replace(interval, start_event_id=uuid4()), version=1)

    await refresh()
    statistics = await readers.get(StatisticsReader)
    ranking = await readers.get(ParticipantRankingReader)
    emojis = await readers.get(EmojiTopReader)
    scope = ("a", "b")
    query = StatisticsQuery(
        guild_discord_id="g",
        channel_discord_ids=scope,
        start=start,
        end=end,
        data_as_of=cutoff,
    )
    result = await statistics.read(query)
    assert result.data_as_of == cutoff
    assert (result.messages, result.unique_authors) == (4, 2)
    assert (result.reaction_additions, result.unique_reactors) == (4, 2)
    assert result.voice_duration == 20 * minute
    assert result.voice_occupied == 10 * minute
    assert result.peak_online == 2

    ranking_query = ParticipantRankingQuery(
        guild_discord_id="g",
        channel_discord_ids=scope,
        start=start,
        end=end,
        data_as_of=cutoff,
        metric=RankingMetric.MESSAGES,
    )

    for metric in RankingMetric:
        ranked = await ranking.read(replace(ranking_query, metric=metric))
        assert [row.user_id for row in ranked] == ["u1", "u2"]
        assert [row.messages for row in ranked] == [2, 1]
        assert [row.reaction_additions for row in ranked] == [2, 2]
        assert [row.voice_duration for row in ranked] == [10 * minute, 10 * minute]
        assert (
            await ranking.most_active(replace(ranking_query, metric=metric))
            == ranked[0]
        )

    for metric in (RankingMetric.REACTIONS, RankingMetric.VOICE):
        winner = await ranking.most_active(
            replace(ranking_query, metric=metric, channel_discord_ids=("a",))
        )
        assert winner is not None and winner.user_id == "u2"

    emoji_query = EmojiTopQuery(
        guild_discord_id="g", channel_discord_ids=scope, start=start, end=cutoff
    )
    first, second = await emojis.read(emoji_query)
    assert (first.emoji_value, first.additions, first.unique_users) == ("100", 3, 2)
    assert (first.normal, first.burst) == (2, 1)
    assert second.emoji_value == "👍"
    (burst,) = await emojis.read(replace(emoji_query, reaction_type=ReactionType.BURST))
    assert burst.additions == burst.unique_users == 1

    member = await statistics.read_member(
        MemberStatisticsQuery(
            guild_discord_id="g",
            channel_discord_ids=scope,
            start=start,
            end=end,
            data_as_of=cutoff,
            user_id="u1",
        )
    )
    assert [row.channel_id for row in member.channels] == ["a", "b"]
    assert all(row.messages == row.reaction_additions == 1 for row in member.channels)
    assert all(row.voice_duration == 5 * minute for row in member.channels)
    assert member.top_emojis[0].additions == 2
    assert member.top_emojis[0].unique_users == 1
    assert member.channels[1].top_emojis[0].burst == 1

    empty = await statistics.read(replace(query, guild_discord_id="missing"))
    assert empty.peak_online == empty.messages == 0
    assert empty.voice_duration == timedelta()
    assert (
        await ranking.most_active(replace(ranking_query, guild_discord_id="missing"))
        is None
    )


async def test_report_uses_one_snapshot_until_last_bucket(
    readers: AsyncContainer,
    refresh: Callable[[], Awaitable[None]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(aggregations, "_BUCKET_SIZE", 1)
    writer = await readers.get(ReactionProjectionWriter)
    reader = await readers.get(EmojiTopReader)
    adapter = await readers.get(ElasticsearchAdapter)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    query = EmojiTopQuery(
        guild_discord_id="g", start=start, end=start + timedelta(days=1)
    )
    first = ReactionEvent(
        event_id=uuid4(),
        guild_id="g",
        channel_id="c",
        message_id="m",
        action="ADD",
        actor_id="1",
        emoji_kind=EmojiKind.CUSTOM,
        emoji_value="100",
        reaction_type=ReactionType.NORMAL,
        effective_at=start,
    )
    await writer.save_history(first, version=1)
    await refresh()
    original = adapter.search
    updated = False

    async def insert_after_first_page(
        index: ElasticsearchIndex, **kwargs: Any
    ) -> dict[str, Any]:
        nonlocal updated
        result = await original(index, **kwargs)

        if not updated:
            updated = True
            await writer.save_history(
                replace(first, event_id=uuid4(), actor_id="2"), version=2
            )
            await refresh()

        return result

    monkeypatch.setattr(adapter, "search", insert_after_first_page)
    (before,) = await reader.read(query)
    (after,) = await reader.read(query)
    assert before.additions == before.unique_users == 1
    assert after.additions == after.unique_users == 2
