"""Reject oversized request bodies before they are read into memory or parsed."""

from starlette.responses import JSONResponse

from app.core.config import get_settings

DEFAULT_LIMIT = 64 * 1024
_MB = 1024 * 1024


def _limit_for(path: str) -> int:
    if path == "/api/admin/documents":
        return (get_settings().max_upload_mb + 1) * _MB  # the file plus multipart framing
    if path == "/api/admin/vehicles/images":
        return 6 * _MB
    if path == "/api/whatsapp/webhook":
        return _MB
    return DEFAULT_LIMIT


class _TooLarge(Exception):
    pass


class BodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = _limit_for(scope["path"])
        rejection = JSONResponse(
            status_code=413,
            content={"error": {"code": "payload_too_large", "message": "The request is too large."}})
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            return await rejection(scope, receive, send)
        received, started, overflowed = 0, False, False

        async def limited_receive():
            nonlocal received, overflowed
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:  # no or false Content-Length: stop reading
                overflowed = True
                raise _TooLarge
            return message

        async def guarded_send(message):
            nonlocal started
            if overflowed:
                return  # the app's error about the cut-off body is replaced below
            started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except _TooLarge:
            pass
        if overflowed and not started:
            await rejection(scope, receive, send)
