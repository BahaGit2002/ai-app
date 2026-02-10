from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class TokenUpdateMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        if hasattr(request.state, "new_tokens"):
            response.headers["X-New-Access-Token"] = request.state.new_tokens[
                "access_token"]
            response.headers["X-New-Refresh-Token"] = request.state.new_tokens[
                "refresh_token"]

        return response
