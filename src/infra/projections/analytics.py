from dataclasses import dataclass

from src.application.ports.readers.activity_timeline.projection_writer import (
    ActivityTimelineProjectionWriter,
)
from src.application.ports.readers.media_gallery.projection_writer import (
    MediaGalleryProjectionWriter,
)
from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.ports.readers.reaction.projection_writer import (
    ReactionProjectionWriter,
)
from src.application.ports.readers.stage_instance.projection_writer import (
    StageInstanceProjectionWriter,
)
from src.application.ports.readers.voice_activity.projection_writer import (
    VoiceActivityProjectionWriter,
)
from src.application.ports.readers.voice_activity.read_model import VoiceSession
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.base import DomainEvent
from src.domain.event.message import (
    MessageDomainEvent,
    MessageEditedDomainEvent,
    MessageOriginRecordedDomainEvent,
)
from src.domain.event.reaction import ReactionDomainEvent
from src.domain.event.stage import StageInstanceDomainEvent
from src.domain.event.voice import VoiceDomainEvent
from src.infra.convertors.activity import ActivityEventConvertor
from src.infra.convertors.media import MessageGalleryConvertor
from src.infra.convertors.message import MessageReadModelConvertor
from src.infra.convertors.reaction import ReactionEventConvertor
from src.infra.convertors.stage import StageInstanceConvertor
from src.infra.convertors.voice import VoiceIntervalConvertor
from src.infra.projections.exception import (
    IncompleteStreamException,
    ProjectionException,
)


@dataclass
class AnalyticsProjectionWriter:
    _messages: MessageProjectionWriter
    _activity: ActivityTimelineProjectionWriter
    _gallery: MediaGalleryProjectionWriter
    _reactions: ReactionProjectionWriter
    _voice: VoiceActivityProjectionWriter
    _stage: StageInstanceProjectionWriter

    async def save(
        self,
        events: list[DomainEvent],
        *,
        last_version: int = -1,
    ) -> None:
        if not events:
            raise IncompleteStreamException()

        latest = events[-1]
        version = latest.aggregate_version.value

        match latest:
            case MessageDomainEvent():
                await self._save_message(events)
            case ReactionDomainEvent():
                reactions = MessageReactionAggregate.rehydrate(events)
                await self._reactions.save_active(
                    ReactionEventConvertor.from_aggregate(reactions, latest),
                    version=version,
                )
            case VoiceDomainEvent():
                VoiceAggregate.rehydrate(events)
                await self._save_voice(events, last_version, version)
            case StageInstanceDomainEvent():
                stage = StageInstanceAggregate.rehydrate(events)
                await self._stage.save(
                    StageInstanceConvertor.from_aggregate(stage),
                    version=version,
                )
            case _:
                raise ProjectionException()

        for event in events:
            if event.aggregate_version.value <= last_version:
                continue

            if not isinstance(event, ActivityDomainEvent):
                raise ProjectionException()

            await self._activity.save(
                ActivityEventConvertor.from_event(event),
                version=event.aggregate_version.value,
            )

            if isinstance(event, ReactionDomainEvent):
                await self._reactions.save_history(
                    ReactionEventConvertor.from_event(event),
                    version=event.aggregate_version.value,
                )

    async def _save_message(self, events: list[DomainEvent]) -> None:
        aggregate = MessageAggregate.rehydrate(events)
        edited_at = None

        for event in events:
            if isinstance(event, MessageEditedDomainEvent):
                timestamp = event.effective_at
            elif (
                isinstance(event, MessageOriginRecordedDomainEvent) and event.edited_at
            ):
                timestamp = event.edited_at
            else:
                continue

            if aggregate.deleted_at is not None and timestamp > aggregate.deleted_at:
                continue

            if edited_at is None or timestamp > edited_at:
                edited_at = timestamp

        message = MessageReadModelConvertor.from_aggregate(
            aggregate,
            edited_at=edited_at,
        )

        await self._messages.save(message)
        await self._gallery.save(
            MessageGalleryConvertor.from_message(message),
            version=message.aggregate_version,
        )

    async def _save_voice(
        self,
        events: list[DomainEvent],
        last_version: int,
        version: int,
    ) -> None:
        for interval in VoiceIntervalConvertor.from_events(
            events, last_version=last_version
        ):
            if isinstance(interval, VoiceSession):
                await self._voice.save_session(
                    interval,
                    version=version,
                )
            else:
                await self._voice.save_segment(
                    interval,
                    version=version,
                )
