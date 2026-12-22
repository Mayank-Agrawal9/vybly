from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


@database_sync_to_async
def get_user_from_token(raw_token: str):
    try:
        token = AccessToken(raw_token)
        user_id = token.get("user_id")
        if not user_id:
            return AnonymousUser()
        user = User.objects.filter(id=user_id, is_active=True, is_suspended=False).first()
        return user or AnonymousUser()
    except (InvalidToken, TokenError):
        return AnonymousUser()


def _extract_token(scope) -> str | None:
    headers = dict(scope.get("headers") or [])
    auth_header = headers.get(b"authorization", b"").decode("utf-8")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()

    query_string = (scope.get("query_string") or b"").decode("utf-8")
    if query_string:
        params = parse_qs(query_string)
        tokens = params.get("token")
        if tokens:
            return tokens[0].strip()
    return None


class JWTAuthMiddleware(BaseMiddleware):
    """
    Authenticates WebSocket connections using SimpleJWT AccessToken via
    Authorization header ('Bearer <token>') or '?token=<token>' query parameter.
    """

    async def __call__(self, scope, receive, send):
        raw_token = _extract_token(scope)
        if raw_token:
            scope["user"] = await get_user_from_token(raw_token)
        else:
            scope["user"] = AnonymousUser()
        return await super().__call__(scope, receive, send)
