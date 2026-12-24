"""Bound request buffering before FastAPI parses JSON. Stream responses unchanged."""

import asyncio
from uuid import uuid4

from opentelemetry.trace import StatusCode
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from telemetry import stage

MAX_BODY = 16 * 1024
BODY_SECONDS = 10


async def read_body(receive: Receive) -> bytes | None:
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            return None
        chunk = message.get("body", b"")
        if len(body) + len(chunk) > MAX_BODY:
            raise OverflowError
        body.extend(chunk)
        if not message.get("more_body"):
            return bytes(body)


class RequestBoundary:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        with stage("http.request") as span:
            context = span.get_span_context()
            request_id = f"{context.trace_id:032x}" if context.is_valid else uuid4().hex

            async def respond(message: Message) -> None:
                if message["type"] == "http.response.start":
                    MutableHeaders(scope=message)["x-request-id"] = request_id
                    status = message["status"]
                    span.set_attribute("http.response.status_code", status)
                    if route := scope.get("route"):
                        span.set_attribute("http.route", route.path)
                    if status >= 400:
                        span.set_attribute("outcome", "error")
                        span.set_status(StatusCode.ERROR)
                await send(message)

            try:
                lengths = Headers(scope=scope).getlist("content-length")
                if lengths:
                    value = lengths[0]
                    if (
                        len(lengths) != 1
                        or not value.isascii()
                        or not value.isdecimal()
                    ):
                        raise ValueError
                    digits = value.lstrip("0") or "0"
                    if len(digits) > len(str(MAX_BODY)) or int(digits) > MAX_BODY:
                        raise OverflowError
                async with asyncio.timeout(BODY_SECONDS):
                    body = await read_body(receive)
            except ValueError:
                error = JSONResponse({"detail": "Invalid Content-Length."}, 400)
            except OverflowError:
                error = JSONResponse({"detail": "Request exceeds 16 KiB."}, 413)
            except TimeoutError:
                error = JSONResponse({"detail": "Request body timed out."}, 408)
            else:
                if body is None:
                    span.set_attribute("outcome", "disconnected")
                    return

                async def replay() -> Message:
                    nonlocal body
                    if body is None:
                        return await receive()
                    data, body = body, None
                    return {"type": "http.request", "body": data, "more_body": False}

                return await self.app(scope, replay, respond)
            await error(scope, receive, respond)
