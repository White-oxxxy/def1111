from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.application.command.media.store_message_media.command import (
    StoreMessageMediaCommand,
)
from src.application.command.media.store_message_media.exception import (
    InvalidMediaException,
)
from src.application.command.message.import_message.command import ImportMessageCommand
from src.application.command.message.import_message.exception import (
    ImportMessageCommandHandlerException,
)
from src.application.command.message.observe_messages_bulk_deleted.command import (
    ObserveMessagesBulkDeletedCommand,
)
from src.application.command.message.observe_messages_bulk_deleted.exception import (
    ObserveMessagesBulkDeletedCommandHandlerException,
)
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_added.exception import (
    ObserveReactionAddedCommandHandlerException,
)
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.application.command.stage.change_stage_topic.command import (
    ChangeStageTopicCommand,
)
from src.application.command.stage.change_stage_topic.exception import (
    ChangeStageTopicCommandHandlerException,
)
from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.observe_voice_state.exception import (
    ObserveVoiceStateCommandHandlerException,
)
from src.application.command.voice.reconcile_voice_state.command import (
    ReconcileVoiceStateCommand,
)
from src.application.command.voice.reconcile_voice_state.exception import (
    ReconcileVoiceStateCommandHandlerException,
)
from src.application.ports.media_storage.metadata import MediaUpload
from src.application.ports.media_storage.reference import MediaReference
from src.domain.event.reaction import ReactionAddedDomainEvent
from tests.factories.events import make_event


def test_import_rejects_edit_before_send() -> None:
    now = datetime.now(UTC)
    with pytest.raises(ImportMessageCommandHandlerException):
        ImportMessageCommand(
            observation_id=uuid4(),
            guild_id="1",
            channel_id="2",
            message_id="3",
            observed_at=now,
            sent_at=now,
            edited_at=now - timedelta(seconds=1),
        )


@pytest.mark.parametrize("ids", [(), ("1", " ")])
def test_bulk_deletion_requires_message_ids(ids: tuple[str, ...]) -> None:
    with pytest.raises(ObserveMessagesBulkDeletedCommandHandlerException):
        ObserveMessagesBulkDeletedCommand(
            observation_id=uuid4(),
            guild_id="1",
            channel_id="2",
            message_ids=ids,
            observed_at=datetime.now(UTC),
        )


def test_reaction_rejects_blank_author() -> None:
    with pytest.raises(ObserveReactionAddedCommandHandlerException):
        ObserveReactionAddedCommand(
            observation_id=uuid4(),
            guild_id="1",
            channel_id="2",
            message_id="3",
            observed_at=datetime.now(UTC),
            reaction=make_event(ReactionAddedDomainEvent).reaction,
            message_author_id=" ",
        )


def test_empty_snapshot_is_explicit() -> None:
    command = RecordReactionSnapshotCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_id="3",
        observed_at=datetime.now(UTC),
        reactions=frozenset(),
    )
    assert command.reactions == frozenset()


@pytest.mark.parametrize(
    ("stage_id", "topic"), [("0", "Topic"), ("invalid", "Topic"), ("5", " ")]
)
def test_stage_requires_valid_id_and_topic(stage_id: str, topic: str) -> None:
    with pytest.raises(ChangeStageTopicCommandHandlerException):
        ChangeStageTopicCommand(
            observation_id=uuid4(),
            guild_id="1",
            channel_id="2",
            observed_at=datetime.now(UTC),
            stage_instance_id=stage_id,
            topic=topic,
        )


def test_connected_voice_requires_flags() -> None:
    with pytest.raises(ObserveVoiceStateCommandHandlerException):
        ObserveVoiceStateCommand(
            observation_id=uuid4(),
            guild_id="1",
            user_id="2",
            channel_id="3",
            observed_at=datetime.now(UTC),
        )

    with pytest.raises(ReconcileVoiceStateCommandHandlerException):
        ReconcileVoiceStateCommand(
            observation_id=uuid4(),
            guild_id="1",
            user_id="2",
            channel_id="3",
            observed_at=datetime.now(UTC),
        )


def test_media_requires_known_source() -> None:
    with pytest.raises(InvalidMediaException):
        StoreMessageMediaCommand(
            observation_id=uuid4(),
            upload=MediaUpload(
                capture_id=uuid4(),
                reference=MediaReference(
                    guild_id="1", message_id="2", source="unknown", media_id="3"
                ),
                content_type="image/gif",
                size_bytes=5,
                checksum="0" * 64,
            ),
        )
