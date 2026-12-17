from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from structlog.contextvars import get_contextvars

from src.infra.adapters.log.context import LogContext
from src.infra.adapters.log.exception import LoggingConfigurationException
from src.presentation.http.middlewares.logging import (
    LoggingMiddleware,
    Receive,
    Scope,
    Send,
)


async def test_http_request_has_local_id_and_inherits_trace() -> None:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    traceparent = f"00-{trace_id}-00f067aa0ba902b7-01".encode()
    request_ids: set[str] = set()

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        state = scope["state"]
        assert state["trace_id"] == trace_id
        assert state["existing"] is True
        assert UUID(state["request_id"]).version == 7
        assert get_contextvars() == {
            "request_id": state["request_id"],
            "trace_id": trace_id,
        }
        request_ids.add(state["request_id"])

    middleware = LoggingMiddleware(app)
    scope = {
        "type": "http",
        "headers": [(b"traceparent", traceparent), (b"authorization", b"private")],
        "state": {"existing": True},
    }

    with LogContext(trace_id="outer"):
        await middleware(scope, AsyncMock(), AsyncMock())
        await middleware(scope, AsyncMock(), AsyncMock())
        assert get_contextvars() == {"trace_id": "outer"}

    assert len(request_ids) == 2
    assert scope["state"] == {"existing": True}


@pytest.mark.parametrize(
    "headers",
    [
        [],
        [(b"traceparent", b"private")],
        [(b"traceparent", b"00-00000000000000000000000000000000-1111111111111111-01")],
        [(b"traceparent", b"00-11111111111111111111111111111111-0000000000000000-01")],
    ],
)
async def test_invalid_trace_and_failing_request(
    headers: list[tuple[bytes, bytes]],
) -> None:
    error = LoggingConfigurationException()

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        assert UUID(get_contextvars()["trace_id"]).version == 4
        raise error

    scope = {"type": "http", "headers": headers}

    with pytest.raises(LoggingConfigurationException) as raised:
        await LoggingMiddleware(app)(scope, AsyncMock(), AsyncMock())

    assert raised.value is error
    assert not get_contextvars()


async def test_lifespan_passes_through_unchanged() -> None:
    app = AsyncMock()
    receive = AsyncMock()
    send = AsyncMock()
    scope = {"type": "lifespan"}

    await LoggingMiddleware(app)(scope, receive, send)

    app.assert_awaited_once_with(scope, receive, send)
