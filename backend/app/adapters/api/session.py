from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request

from app.adapters.api.schemas import ApiModel, Identifier
from app.application.sessions import ForbiddenUserError, SessionService

router = APIRouter()


class SessionRequest(ApiModel):
    user_id: Identifier


class SessionOut(ApiModel):
    token: str
    user_id: str
    expires_at: datetime


def get_session_service(request: Request) -> SessionService:
    service = request.app.state.session_service
    if not isinstance(service, SessionService):
        raise RuntimeError("session service is not configured")
    return service


Sessions = Annotated[SessionService, Depends(get_session_service)]


def _bearer(authorization: str | None) -> str | None:
    scheme, _, token = (authorization or "").partition(" ")
    return token.strip() or None if scheme.lower() == "bearer" else None


async def session_user(
    request: Request,
    sessions: Sessions,
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """The caller's user id, from the token only. A {user_id} in the path must match it."""
    user_id = await sessions.user_for(_bearer(authorization))
    named = request.path_params.get("user_id")
    if named is not None and named != user_id:
        raise ForbiddenUserError(named)
    return user_id


SessionUser = Annotated[str, Depends(session_user)]


@router.post("/session", status_code=201)
async def start_session(body: SessionRequest, sessions: Sessions) -> SessionOut:
    s = await sessions.start(body.user_id)
    return SessionOut(token=s.token, user_id=s.user_id, expires_at=s.expires_at)
