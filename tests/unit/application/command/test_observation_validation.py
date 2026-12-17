from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.application.command.message.import_message.command import ImportMessageCommand
from src.application.command.message.import_message.exception import (
    ImportMessageCommandHandlerException,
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
