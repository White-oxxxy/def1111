import json
import logging
from collections.abc import Iterator
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
import structlog
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from structlog.contextvars import bound_contextvars, get_contextvars

from src.application.handler_log import HandlerLogContext
from src.infra.adapters.inbox_outbox.adapters import inbox, outbox
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.log.config import LoggingConfig
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.exception import LoggingConfigurationException
from src.infra.adapters.log.main import configure_logging
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message

logger = logging.getLogger(__name__)


@pytest.fixture(autouse=True)
def isolate_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    root = logging.getLogger()
    level = root.level
    logger_class = logging.getLoggerClass()
    config = structlog.get_config() if structlog.is_configured() else None
    monkeypatch.setattr(root, "handlers", [])
    monkeypatch.setenv("LOG_LEVEL", "info")
    monkeypatch.setenv("LOG_FORMAT", "json")

    try:
        yield

    finally:
        root.setLevel(level)
        logging.setLoggerClass(logger_class)

        if config is None:
            structlog.reset_defaults()
        else:
            structlog.configure(**config)


def test_log_record_includes_only_allowed_attributes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    event_id = uuid4()

    with bound_contextvars(trace_id="trace", token="private", partition=1):
        logger.info(
            msg="Событие принято",
            extra={
                "log_type": LogType.ANALYTIC,
                "event_id": event_id,
                "partition": 2,
                "payload": "private",
                "password": "private",
                "message_id": {"value": "private"},
            },
        )

    output = capsys.readouterr().out
    record = json.loads(output)

    assert "private" not in output
    assert len(output.splitlines()) == 1
    assert UUID(record["log_id"]).version == 7
    assert datetime.fromisoformat(record["occurred_at"]).utcoffset() == timedelta(0)
    assert record["service"] == "analytics"
    assert record["logger_name"] == __name__
    assert record["level"] == "INFO"
    assert record["log_type"] == "analytic"
    assert record["message"] == "Событие принято"
    assert (
        record["attributes"].pop("func_name")
        == test_log_record_includes_only_allowed_attributes.__name__
    )
    assert int(record["attributes"].pop("lineno")) > 0
    assert record["attributes"] == {
        "event_id": str(event_id),
        "trace_id": "trace",
        "partition": "2",
    }


def test_log_does_not_render_arguments_or_tracebacks(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()

    try:
        raise ValueError("private validation input")

    except ValueError as err:
        logger.exception(
            msg="Invalid event",
            extra={
                "log_type": LogType.DEV,
                "error": str(err),
            },
            stack_info=True,
        )

    record = logger.makeRecord(
        name=__name__,
        level=logging.ERROR,
        fn=__file__,
        lno=1,
        msg="Failed to process %s",
        args=("private content",),
        exc_info=None,
        extra={"log_type": LogType.DEV},
    )
    logger.handle(record)
    output = capsys.readouterr().out
    error, template = map(json.loads, output.splitlines())

    assert "private" not in output
    assert "Traceback" not in output
    assert error["attributes"]["error_type"] == "ValueError"
    assert template["message"] == "Failed to process %s"
    assert error["log_id"] != template["log_id"]


def test_structlog_uses_the_same_format(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    log = structlog.get_logger(__name__).bind(log_type=LogType.DEV)
    log.info("Projection updated", aggregate_version=3, text="private")

    record = json.loads(capsys.readouterr().out)

    assert record["log_type"] == "dev"
    assert record["message"] == "Projection updated"
    assert record["attributes"]["aggregate_version"] == "3"
    assert (
        record["attributes"]["func_name"]
        == test_structlog_uses_the_same_format.__name__
    )
    assert int(record["attributes"]["lineno"]) > 0
    assert "private" not in str(record)


async def test_kafka_and_schema_registry_share_message_context(
    adapter: FastStreamKafkaAdapter,
    event: EventDeletedIntegrationEvent,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LoggingConfig(level="DEBUG"))
    message = Message(body=event, partition=0, headers={"token": "private"})

    with bound_contextvars(trace_id="request", operation="outer"):
        await adapter.publish_message("private", "events", message)
        assert get_contextvars() == {"trace_id": "request", "operation": "outer"}

    output = capsys.readouterr().out
    encoded, published = map(json.loads, output.splitlines())

    assert "private" not in output
    assert encoded["attributes"]["operation"] == "schema_registry.encode"
    assert published["attributes"]["operation"] == "kafka.publish"

    for record in (encoded, published):
        attributes = record["attributes"]
        assert attributes["trace_id"] == "request"
        assert attributes["event_id"] == str(event.event_id)
        assert attributes["aggregate_id"] == event.aggregate_id
        assert attributes["message_id"] == str(message.id)
        assert attributes["topic"] == "events"
        assert attributes["partition"] == "0"


@pytest.mark.parametrize("queue", ["inbox", "outbox"])
async def test_failed_flush_uses_context_after_the_row_expires(
    queue: str,
    event: EventDeletedIntegrationEvent,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(LoggingConfig(level="ERROR"))
    session = MagicMock(spec=AsyncSession)
    row = MagicMock(
        event_id=event.event_id,
        event_type=event.event_type,
        aggregate_id=event.aggregate_id,
        aggregate_type=event.aggregate_type,
        aggregate_version=event.aggregate_version,
    )
    error = SQLAlchemyError("private")

    async def fail() -> None:
        del row.event_id
        raise error

    session.flush.side_effect = fail
    pending = AsyncMock(return_value=row)

    if queue == "inbox":
        monkeypatch.setattr(inbox, "next_pending", pending)
        adapter = inbox.SQLAlchemyInboxAdapter(session, MagicMock(), MagicMock())
    else:
        monkeypatch.setattr(outbox, "next_pending", pending)
        adapter = outbox.SQLAlchemyOutboxAdapter(
            session, MagicMock(), MagicMock(), MagicMock()
        )

    with pytest.raises(SQLAlchemyError) as raised:
        if isinstance(adapter, inbox.SQLAlchemyInboxAdapter):
            await adapter.get_next_pending(subscription=InboxSubscription.COMMAND)
        else:
            await adapter.get_next_pending()

    output = capsys.readouterr().out
    attributes = json.loads(output)["attributes"]

    assert raised.value is error
    assert attributes["event_id"] == str(event.event_id)
    assert attributes["operation"] == f"{queue}.get_next_pending"
    if queue == "inbox":
        assert attributes["subscription"] == "command"
    else:
        assert "subscription" not in attributes
    assert attributes["error_type"] == "SQLAlchemyError"
    assert "private" not in output
    assert not get_contextvars()


def test_unmarked_records_and_unknown_types_are_ignored(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    logger.warning(
        msg="Unmarked",
    )
    logger.warning(
        msg="Unknown",
        extra={
            "log_type": "unknown",
        },
    )

    assert not capsys.readouterr().out


def test_configure_logging_is_idempotent(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    configure_logging()
    logger.debug(
        msg="Debug enabled",
        extra={
            "log_type": LogType.DEV,
        },
    )

    assert json.loads(capsys.readouterr().out)["level"] == "DEBUG"


@pytest.mark.parametrize("output_format", ["json", "console"])
def test_loggers_ignore_arbitrary_objects(
    output_format: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class PrivateData:
        def __str__(self) -> str:
            raise AssertionError

        def __repr__(self) -> str:
            raise AssertionError

        def __structlog__(self) -> str:
            raise AssertionError

    configure_logging(LoggingConfig(format=output_format))
    private = PrivateData()
    logger.info(
        msg="Received",
        extra={
            "log_type": LogType.DEV,
            "event_id": private,
            "payload": private,
        },
    )
    log = structlog.get_logger(__name__).bind(log_type=LogType.DEV)

    try:
        raise ValueError("private")

    except ValueError:
        log.exception("Rejected", event_id=private, error=private)

    output = capsys.readouterr()

    assert not output.err
    assert len(output.out.splitlines()) == 2
    assert "Received" in output.out
    assert "Rejected" in output.out
    assert "ValueError" in output.out
    assert "private" not in output.out
    assert "event_id" not in output.out


def test_console_format_from_env(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("LOG_FORMAT", "CONSOLE")
    configure_logging()

    with bound_contextvars(request_id="request", token="private"):
        logger.info(
            msg="Projection loaded",
            extra={
                "log_type": LogType.DEV,
            },
        )

    output = capsys.readouterr().out

    assert "Projection loaded" in output
    assert "request_id=request" in output
    assert "private" not in output


@pytest.mark.parametrize(
    ("name", "value"),
    [("LOG_FORMAT", "file"), ("LOG_LEVEL", "verbose")],
)
def test_invalid_logging_config(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    value: str,
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(LoggingConfigurationException):
        configure_logging()


def test_handler_analytics_retain_inbox_context_in_json(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    event_id = uuid4()
    observation_id = uuid4()

    with (
        bound_contextvars(event_id=event_id, trace_id="trace"),
        HandlerLogContext(
            logger=logger,
            handler_name="ObserveMessageCreatedCommandHandler",
            operation="command.handle",
            observation_id=observation_id,
        ),
    ):
        logger.info(
            msg="Technical operation",
            extra={
                "log_type": LogType.DEV,
                "operation": "outbox.add",
            },
        )

    technical, analytic = [
        json.loads(line) for line in capsys.readouterr().out.splitlines()
    ]
    assert technical["log_type"] == "dev"
    assert technical["attributes"]["operation"] == "outbox.add"
    assert analytic["log_type"] == "analytic"
    attributes = analytic["attributes"]
    assert attributes["handler_name"] == "ObserveMessageCreatedCommandHandler"
    assert attributes["operation"] == "command.handle"
    assert attributes["outcome"] == "completed"
    assert attributes["event_id"] == str(event_id)
    assert attributes["observation_id"] == str(observation_id)
    assert attributes["trace_id"] == "trace"
    assert float(attributes["duration_ms"]) >= 0
