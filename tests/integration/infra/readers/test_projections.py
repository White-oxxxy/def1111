from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from dishka import AsyncContainer

from src.application.ports.readers.activity_timeline.projection_writer import (
    ActivityTimelineProjectionWriter,
)
from src.application.ports.readers.activity_timeline.query import ActivityTimelineQuery
from src.application.ports.readers.activity_timeline.read_model import (
    ActivityEvent,
    ActivityParticipant,
)
from src.application.ports.readers.activity_timeline.reader import (
    ActivityTimelineReader,
)
from src.application.ports.readers.media_gallery.projection_writer import (
    MediaGalleryProjectionWriter,
)
from src.application.ports.readers.media_gallery.query import MediaGalleryQuery
from src.application.ports.readers.media_gallery.read_model import (
    GalleryItem,
    MessageGallery,
)
from src.application.ports.readers.media_gallery.reader import MediaGalleryReader
from src.application.ports.readers.reaction.projection_writer import (
    ReactionProjectionWriter,
)
from src.application.ports.readers.reaction.query import (
    ActiveReactionsQuery,
    ReactionHistoryQuery,
)
from src.application.ports.readers.reaction.read_model import (
    ActiveReaction,
    MessageReactions,
    ReactionEvent,
)
from src.application.ports.readers.reaction.reader import ReactionReader
from src.application.ports.readers.stage_instance.projection_writer import (
    StageInstanceProjectionWriter,
)
from src.application.ports.readers.stage_instance.query import StageInstanceQuery
from src.application.ports.readers.stage_instance.read_model import StageInstance
from src.application.ports.readers.stage_instance.reader import StageInstanceReader
from src.application.ports.readers.voice_activity.projection_writer import (
    VoiceActivityProjectionWriter,
)
from src.application.ports.readers.voice_activity.query import VoiceActivityQuery
from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)
from src.application.ports.readers.voice_activity.reader import VoiceActivityReader
from src.domain.values.message.media import MessageMediaKind
from src.domain.values.reaction.base import EmojiKind, ReactionType
from src.domain.values.voice.base import VoiceFlagsValue


async def test_timeline_reactions_voice_and_stage(
    readers: AsyncContainer,
    refresh: Callable[[], Awaitable[None]],
) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC, microsecond=123456)
    end = start + timedelta(days=1)
    activity = await readers.get(ActivityTimelineProjectionWriter)
    event = ActivityEvent(
        event_id=UUID(int=1),
        guild_id="g",
        channel_id="c",
        event_type="analytics.reaction.added",
        observed_at=start,
        effective_at=start,
        participants=(
            ActivityParticipant(user_id="1", role="ACTOR"),
            ActivityParticipant(user_id="2", role="MESSAGE_AUTHOR"),
        ),
    )
    second = replace(event, event_id=UUID(int=2))

    for item in (
        event,
        second,
        replace(event, event_id=uuid4(), effective_at=end),
        replace(event, event_id=uuid4(), guild_id="other"),
        replace(event, event_id=uuid4(), channel_id="other"),
    ):
        await activity.save(item, version=1)

    reactions = await readers.get(ReactionProjectionWriter)
    reaction = ReactionEvent(
        event_id=event.event_id,
        guild_id="g",
        channel_id="c",
        message_id="m",
        action="ADD",
        actor_id="1",
        emoji_kind=EmojiKind.CUSTOM,
        emoji_value="100",
        reaction_type=ReactionType.BURST,
        effective_at=start,
    )
    active = MessageReactions(
        guild_id="g",
        channel_id="c",
        message_id="m",
        closed=False,
        reactions=(
            ActiveReaction(
                user_id="1",
                emoji_kind=EmojiKind.CUSTOM,
                emoji_value="100",
                reaction_type=ReactionType.BURST,
            ),
        ),
    )
    await reactions.save_history(reaction, version=1)
    await reactions.save_active(active, version=1)

    voice = await readers.get(VoiceActivityProjectionWriter)
    session = VoiceSession(
        start_event_id=uuid4(),
        guild_id="g",
        channel_id="c",
        user_id="1",
        start_at=start - timedelta(hours=1),
        start_reason="join",
    )
    segment = VoiceStateSegment(
        session_start_event_id=session.start_event_id,
        segment_event_id=uuid4(),
        guild_id="g",
        channel_id="c",
        user_id="1",
        start_at=start,
        flags=VoiceFlagsValue(muted=True),
    )
    await voice.save_session(session, version=1)
    await voice.save_session(
        replace(session, start_event_id=uuid4(), end_at=start), version=1
    )
    await voice.save_session(
        replace(session, start_event_id=uuid4(), start_at=end), version=1
    )
    await voice.save_segment(segment, version=1)
    stages = await readers.get(StageInstanceProjectionWriter)
    stage = StageInstance(
        guild_id="g",
        channel_id="c",
        stage_instance_id="s",
        aggregate_id=uuid4(),
        started_at=start - timedelta(hours=1),
        topic="hello",
    )
    ended = replace(
        stage,
        stage_instance_id="s2",
        aggregate_id=uuid4(),
        started_at=None,
        ended_at=start,
    )
    await stages.save(stage, version=1)
    await stages.save(ended, version=1)
    await stages.save(
        replace(
            ended,
            stage_instance_id="s3",
            aggregate_id=uuid4(),
            discovered_at=start - timedelta(hours=1),
        ),
        version=1,
    )
    await refresh()
    timeline = await readers.get(ActivityTimelineReader)
    query = ActivityTimelineQuery(
        guild_discord_id="g",
        channel_discord_ids=("c",),
        start=start,
        end=end,
        limit=1,
        user_id="1",
        role="ACTOR",
    )
    first = await timeline.read(query)
    assert first.items == (second,)
    assert first.next_cursor is not None
    last = await timeline.read(replace(query, after=first.next_cursor))
    assert last.items == (event,)
    assert last.next_cursor is None
    assert not (await timeline.read(replace(query, role="MESSAGE_AUTHOR"))).items

    reaction_reader = await readers.get(ReactionReader)
    history = await reaction_reader.read_history(
        ReactionHistoryQuery(
            guild_discord_id="g",
            start=start,
            end=end,
            actor_id="1",
            reaction_type=ReactionType.BURST,
        )
    )
    assert history.items == (reaction,)
    state_query = ActiveReactionsQuery(guild_discord_id="g", message_id="m")
    assert await reaction_reader.read_active(state_query) == active
    assert (
        await reaction_reader.read_active(
            replace(state_query, channel_discord_ids=("other",))
        )
        is None
    )
    assert (
        await reaction_reader.read_active(
            replace(state_query, guild_discord_id="other")
        )
        is None
    )

    voice_reader = await readers.get(VoiceActivityReader)
    voice_query = VoiceActivityQuery(
        guild_discord_id="g", start=start, end=end, user_id="1"
    )
    assert (await voice_reader.read_sessions(voice_query)).items == (session,)
    assert (await voice_reader.read_segments(voice_query)).items == (segment,)

    stage_reader = await readers.get(StageInstanceReader)
    stage_query = StageInstanceQuery(
        guild_discord_id="g", start=start, end=end, limit=1
    )
    page = await stage_reader.read(stage_query)
    assert page.items == (stage,)
    assert page.next_cursor is not None
    last_stage = await stage_reader.read(replace(stage_query, after=page.next_cursor))
    assert last_stage.items == (ended,)
    assert last_stage.next_cursor is None


async def test_gallery_items_and_count(
    readers: AsyncContainer,
    refresh: Callable[[], Awaitable[None]],
) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = start + timedelta(days=1)
    writer = await readers.get(MediaGalleryProjectionWriter)
    media = tuple(
        GalleryItem(media_id=str(i), file_id=uuid4(), source="attachment", kind=kind)
        for i, kind in enumerate(("gif", "image", "gif", "gif"))
    )
    gallery = MessageGallery(
        guild_id="g",
        channel_id="c",
        message_id="2",
        author_id="u",
        sent_at=start,
        deleted=False,
        media=media,
    )
    for item in (
        gallery,
        replace(gallery, message_id="1", media=media[:1]),
        replace(gallery, message_id="3", author_id="other"),
        replace(gallery, message_id="4", channel_id="other"),
        replace(gallery, message_id="5", sent_at=end),
        replace(gallery, guild_id="other"),
        replace(gallery, message_id="6", deleted=True, media=None),
    ):
        await writer.save(item, version=1)

    await refresh()
    reader = await readers.get(MediaGalleryReader)
    query = MediaGalleryQuery(
        guild_discord_id="g",
        channel_discord_ids=("c",),
        start=start,
        end=end,
        author_id="u",
        kind=MessageMediaKind.GIF,
        limit=1,
    )
    assert await reader.count(query) == 4
    assert await reader.count(replace(query, kind=None)) == 5
    cursor = None
    for message_id, media_id in (("2", "0"), ("2", "2"), ("2", "3"), ("1", "0")):
        result = await reader.read(replace(query, after=cursor))
        assert result.total == 4
        (entry,) = result.items
        assert (entry.message_id, entry.media.media_id) == (message_id, media_id)
        cursor = result.next_cursor
    assert cursor is None
