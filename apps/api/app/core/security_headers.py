"""Headers that tell the browser to be careful with what the API returns."""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response

# The interactive docs (development only) load scripts, so no CSP for them.
_DOCS = ("/docs", "/redoc")


def security_headers(
    production: bool,
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    async def add(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"  # never guess a file type
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "no-referrer"
        headers["Cache-Control"] = "no-store"  # private data: keep no copies
        if not request.url.path.startswith(_DOCS):
            headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'"
            )
        if production:  # HTTPS only from now on
            headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    return add
