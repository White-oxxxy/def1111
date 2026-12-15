from sqlalchemy import (
    Select,
    select,
    tuple_,
)
from sqlalchemy.orm import aliased

from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel


def next_pending[T: (InboxMessageModel, OutboxMessageModel)](
    model: type[T],
) -> Select[T]:
    previous = aliased(model)

    has_predecessor = (
        select(previous.id)
        .where(
            previous.source_context == model.source_context,
            previous.aggregate_type == model.aggregate_type,
            previous.aggregate_id == model.aggregate_id,
            previous.status.in_((MessageStatus.PENDING, MessageStatus.PROCESSING)),
            tuple_(previous.event_created_at, previous.id)
            < tuple_(model.event_created_at, model.id),
        )
        .exists()
    )

    return (
        select(model)
        .where(
            model.status == MessageStatus.PENDING,
            ~has_predecessor,
        )
        .order_by(model.event_created_at, model.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
