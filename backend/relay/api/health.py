from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from relay.persistence.db import Database

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: Literal["ok", "unavailable"]


def database(request: Request) -> Database:
    return cast(Database, request.app.state.database)


@router.get("/live")
async def live() -> Health:
    return Health(status="ok")


@router.get("/ready")
async def ready(response: Response, db: Annotated[Database, Depends(database)]) -> Health:
    if await db.ready():
        return Health(status="ok")
    response.status_code = 503
    return Health(status="unavailable")
