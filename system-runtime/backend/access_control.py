"""Single-owner HTTP Basic guard for the local runtime."""
import base64
import binascii
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class LocalAccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, password: str):
        super().__init__(app)
        self.password = password

    async def dispatch(self, request, call_next):
        # The container health probe must not expose case data.
        if request.url.path == "/ready" and request.method in {"GET", "HEAD"}:
            return await call_next(request)
        if not self.password:
            # Direct development/test mode only. Compose requires a password.
            return await call_next(request)
        authorization = request.headers.get("authorization", "")
        try:
            scheme, token = authorization.split(" ", 1)
            if scheme.lower() != "basic":
                raise ValueError("unsupported authentication")
            credentials = base64.b64decode(token, validate=True)
            valid = secrets.compare_digest(credentials, ("owner:" + self.password).encode("utf-8"))
        except (ValueError, binascii.Error):
            valid = False
        if not valid:
            return JSONResponse({"detail": "Authentication required"}, status_code=401,
                                headers={"WWW-Authenticate": 'Basic realm="Project Jiwoo"'})
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            expected = f"{request.url.scheme}://{request.url.netloc}"
            if (origin and origin != expected) or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Cross-origin write rejected"}, status_code=403)
        return await call_next(request)
