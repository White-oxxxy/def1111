from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.infra.adapters.inbox_outbox.adapters.inbox import SQLAlchemyInboxAdapter
from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.db.convertors.inbox import InboxMessageModelConvertor


async def test_unrelated_integrity_errors_are_not_duplicates(
    incoming: IntegrationEventInboxMessageConvertor,
    event: EventDeletedIntegrationEvent,
) -> None:
    session = MagicMock(spec=AsyncSession)
    error = IntegrityError(None, None, Exception())
    session.flush.side_effect = error

    inbox = SQLAlchemyInboxAdapter(session, InboxMessageModelConvertor(), incoming)
    with pytest.raises(IntegrityError) as raised:
        await inbox.add(event, subscription=InboxSubscription.COMMAND)

    assert raised.value is error
