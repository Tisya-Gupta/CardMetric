import logging
import time
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import problem
from app.core.config import get_settings
from app.core.logging import request_id_var

logger = logging.getLogger("app.request")
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
MAX_JSON_BYTES = 256 * 1024
SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"same-origin",
    b"cache-control": b"private, no-store",
    b"content-security-policy": b"default-src 'none'; frame-ancestors 'none'",
}


class RequestGuard:
    """Request id, security headers, body limits and cross-site request protection.

    State-changing requests must carry the X-CardMetric-Request header. Browsers only let another
    origin send a custom header after a CORS preflight, which this API never approves. When an Origin
    header is present it must also be one of ours.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    def _reject(self, scope: Scope, headers: dict[bytes, bytes]):
        if scope["method"] not in UNSAFE:
            return None
        settings = get_settings()
        origin = headers.get(b"origin", b"").decode()
        if b"x-cardmetric-request" not in headers or (origin and origin not in settings.allowed_origins):
            return problem(
                403, "CROSS_SITE_REQUEST", "Request blocked", "This request did not come from CardMetric"
            )
        multipart = headers.get(b"content-type", b"").startswith(b"multipart/form-data")
        limit = (
            max(settings.source_max_bytes, settings.receipt_max_bytes) + 64 * 1024
            if multipart
            else MAX_JSON_BYTES
        )
        length = headers.get(b"content-length", b"")
        if not length.isdigit() and headers.get(b"transfer-encoding"):
            return problem(411, "LENGTH_REQUIRED", "Length required", "Send a Content-Length header")
        if length.isdigit() and int(length) > limit:
            return problem(413, "PAYLOAD_TOO_LARGE", "Too large", "The request is too large")
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid4().hex[:16]
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                present = {name.lower() for name, _ in message["headers"]}
                extra = [(k, v) for k, v in SECURITY_HEADERS.items() if k not in present]
                if scope["path"] in ("/api/docs", "/api/openapi.json"):
                    extra = [(k, v) for k, v in extra if k != b"content-security-policy"]
                message["headers"] = [*message["headers"], *extra, (b"x-request-id", request_id.encode())]
            await send(message)

        try:
            rejection = self._reject(scope, dict(scope["headers"]))
            await (rejection or self.app)(scope, receive, send_with_headers)
        finally:
            elapsed = round((time.perf_counter() - started) * 1000)
            logger.info("%s %s %s %sms", scope["method"], scope["path"], status, elapsed)
            request_id_var.reset(token)
