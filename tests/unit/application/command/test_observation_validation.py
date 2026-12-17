from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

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
