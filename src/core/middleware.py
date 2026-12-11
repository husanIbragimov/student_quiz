import logging
import time
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.core.logging import request_id_var

logger = logging.getLogger("request")


class RequestLogMiddleware:
    """Gives each request an id and logs its status and duration.

    Pure ASGI: BaseHTTPMiddleware is slower and buffers streamed responses.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        request_id_var.set(request_id)
        started_at = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            elapsed_ms = (time.perf_counter() - started_at) * 1000
            logger.info("%s %s %s %.0fms", scope["method"], scope["path"], status, elapsed_ms)
