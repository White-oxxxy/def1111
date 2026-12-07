import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import (
    Result,
    Select,
    Update,
    select,
    update,
)
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageAlreadyExistException,
    InboxMessageNotFoundException,
)
from src.infra.adapters.inbox_outbox.message import (
    InboxMessage,
    MessageStatus,
)
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.message_broker.integration_event import BaseIntegrationEvent
from src.infra.db.convertors.inbox import InboxMessageModelConvertor
from src.infra.db.models.inbox import InboxMessageModel

logger = logging.getLogger(__name__)


@dataclass
class SQLAlchemyInboxAdapter(Inbox):
    _session: AsyncSession
    _model_message_convertor: InboxMessageModelConvertor
    _integration_event_message_convertor: IntegrationEventInboxMessageConvertor

    async def add(self, event: BaseIntegrationEvent) -> None:
        message: InboxMessage = self._integration_event_message_convertor.to_message(event=event)

        message_orm: InboxMessageModel = self._model_message_convertor.to_orm(message=message)

        self._session.add(message_orm)

        try:
            await self._session.flush()

        except IntegrityError as err:
            logger.exception(
                msg="Inbox: integrity error while adding message",
                extra={
                    "event_id": event.event_id,
                    "error": str(err),
                    "log_type": LogType.DEV,
                },
            )

            raise InboxMessageAlreadyExistException(event_id=event.event_id) from err

    async def get_next_pending(self) -> BaseIntegrationEvent | None:
        stmt: Select[InboxMessageModel] = (
            select(InboxMessageModel)
            .where(InboxMessageModel.status == MessageStatus.PENDING)
            .order_by(InboxMessageModel.event_created_at.asc())
            .with_for_update(skip_locked=True)
            .limit(1)
        )

        result: Result[InboxMessageModel] = await self._session.execute(statement=stmt)

        message_orm: InboxMessageModel | None = result.scalar_one_or_none()

        if message_orm is None:
            logger.debug(
                msg="Inbox: no pending messages",
                extra={"log_type": LogType.DEV,},
            )

            return None

        logger.info(
            msg="Inbox: picked pending message",
            extra={
                "event_id": message_orm.event_id,
                "log_type": LogType.DEV,
            },
        )

        message_orm.status = MessageStatus.PROCESSING

        try:
            await self._session.flush()

        except SQLAlchemyError as err:
            logger.exception(
                msg="Inbox: flush error while changing status to PROCESSING",
                extra={
                    "event_id": message_orm.event_id,
                    "error": str(err),
                    "log_type": LogType.DEV,
                },
            )

            raise

        message: InboxMessage = self._model_message_convertor.from_orm(model=message_orm)

        event: BaseIntegrationEvent = self._integration_event_message_convertor.to_event(
            message=message
        )

        return event

    async def mark_as_processed(self, event_id: UUID) -> None:
        stmt: Update = (
            update(InboxMessageModel)
            .where(
                InboxMessageModel.event_id == event_id,
                InboxMessageModel.status == MessageStatus.PROCESSING,
            )
            .values(status=MessageStatus.PUBLISHED)
            .execution_options(synchronize_session="fetch")
            .returning(InboxMessageModel)
        )

        result: Result[InboxMessageModel] = await self._session.execute(statement=stmt)

        message_orm: InboxMessageModel | None = result.scalar_one_or_none()

        if message_orm is None:
            logger.warning(
                msg="Inbox: message not found to mark as PROCESSED",
                extra={
                    "event_id": event_id,
                    "log_type": LogType.DEV,
                },
            )

            raise InboxMessageNotFoundException(event_id=str(event_id))

        try:
            await self._session.flush()

        except SQLAlchemyError as err:
            logger.exception(
                msg="Inbox: flush error while changing status to PROCESSED",
                extra={
                    "event_id": message_orm.event_id,
                    "error": str(err),
                    "log_type": LogType.DEV,
                },
            )

            raise

        else:
            logger.info(
                msg="Inbox: message marked as PROCESSED",
                extra={
                    "event_id": event_id,
                    "log_type": LogType.DEV,
                },
            )

    async def mark_as_failed(self, event_id: UUID) -> None:
        stmt: Update = (
            update(InboxMessageModel)
            .where(
                InboxMessageModel.event_id == event_id,
                InboxMessageModel.status == MessageStatus.PROCESSING,
            )
            .values(status=MessageStatus.FAILED)
            .execution_options(synchronize_session="fetch")
            .returning(InboxMessageModel)
        )

        result: Result[InboxMessageModel] = await self._session.execute(statement=stmt)

        message_orm: InboxMessageModel | None = result.scalar_one_or_none()

        if message_orm is None:
            logger.warning(
                msg="Inbox: message not found to mark as FAILED",
                extra={
                    "event_id": event_id,
                    "log_type": LogType.DEV,
                },
            )

            raise InboxMessageNotFoundException(event_id=str(event_id))

        try:
            await self._session.flush()

        except SQLAlchemyError as err:
            logger.exception(
                msg="Inbox: flush error while changing status to FAILED",
                extra={
                    "event_id": message_orm.event_id,
                    "error": str(err),
                    "log_type": LogType.DEV,
                },
            )

            raise

        else:
            logger.info(
                msg="Inbox: message marked as FAILED",
                extra={
                    "event_id": event_id,
                    "log_type": LogType.DEV,
                },
            )

    async def to_processed(self) -> list[BaseIntegrationEvent]:
        stmt: Select[InboxMessageModel] = (
            select(InboxMessageModel)
            .where(InboxMessageModel.status == MessageStatus.PENDING)
            .with_for_update(skip_locked=True)
        )

        result: Result[InboxMessageModel] = await self._session.execute(statement=stmt)

        message_orms: list[InboxMessageModel] = list(result.scalars().all())

        if len(message_orms) == 0:
            logger.debug(
                msg="Inbox: no pending messages to process",
                extra={"log_type": LogType.DEV,},
            )

            return []

        logger.info(
            msg="Inbox: picked pending messages",
            extra={
                "message_count": len(message_orms),
                "log_type": LogType.DEV,
            },
        )

        for message_orm in message_orms:
            message_orm.status = MessageStatus.PROCESSING

        try:
            await self._session.flush()

        except SQLAlchemyError as err:
            logger.exception(
                msg="Inbox: flush error while bulk changing status to PROCESSING",
                extra={
                    "session_id": id(self._session),
                    "error": str(err),
                    "log_type": LogType.DEV,
                },
            )

            raise

        events: list[BaseIntegrationEvent] = []

        for message_orm in message_orms:
            inbox_message: InboxMessage = self._model_message_convertor.from_orm(model=message_orm)

            event: BaseIntegrationEvent = self._integration_event_message_convertor.to_event(
                message=inbox_message
            )

            events.append(event)

        return events
