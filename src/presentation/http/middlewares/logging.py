import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from src.domain.uuid7 import uuid7_native
from src.infra.adapters.log.context import LogContext

type Scope = dict[str, Any]
type Message = dict[str, Any]
type Receive = Callable[[], Awaitable[Message]]
type Send = Callable[[Message], Awaitable[None]]
type ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

TRACEPARENT = re.compile(rb"00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}")


def _trace_id(scope: Scope) -> str:
    for name, value in scope.get("headers", ()):
        if name.lower() != b"traceparent":
            continue

        match = TRACEPARENT.fullmatch(value)

        if match and int(match[1], 16) and int(match[2], 16):
            return match[1].decode("ascii")

        break

    return uuid4().hex


@dataclass(frozen=True, slots=True)
class LoggingMiddleware:
    app: ASGIApp

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)

            return

        request_id = str(uuid7_native())
        trace_id = _trace_id(scope)
        state = {
            **scope.get("state", {}),
            "request_id": request_id,
            "trace_id": trace_id,
        }

        with LogContext(request_id=request_id, trace_id=trace_id):
            await self.app({**scope, "state": state}, receive, send)
