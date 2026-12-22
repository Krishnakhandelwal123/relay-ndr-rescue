"""Pilot accounts and separate, revocable browser capabilities."""

import asyncio
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from relay.application.agent import tag
from relay.persistence.db import Database
from relay.persistence.models import Tenant
from relay.persistence.web import Access, Operator


def now() -> datetime:
    return datetime.now(UTC)


def password_hash(value: str, salt: bytes | None = None) -> bytes:
    salt = salt or secrets.token_bytes(16)
    return salt + hashlib.pbkdf2_hmac("sha256", value.encode(), salt, 600000)


def database(request: Request) -> Database:
    db: Database = request.app.state.database
    return db


def tenant(request: Request) -> UUID:
    tid = request.app.state.config.tms_tenant_id
    if not isinstance(tid, UUID):
        raise HTTPException(503)
    return tid


def browser(request: Request) -> None:
    config = request.app.state.config
    if request.method != "GET" and (
        request.headers.get("x-relay") != "browser"
        or request.headers.get("origin") != config.web_origin
    ):
        raise HTTPException(403)
    if config.relay_env == "production" and not config.web_origin.startswith("https://"):
        raise HTTPException(503)


router = APIRouter(prefix="/api", dependencies=[Depends(browser)])


async def issue(
    s: AsyncSession,
    request: Request,
    response: Response,
    kind: str,
    operator: UUID | None = None,
    chat: UUID | None = None,
) -> UUID:
    scope = uuid4()
    token = secrets.token_urlsafe(32)
    name = "relay_" + kind
    lifespan = 28800 if kind == "ops" else 1800
    previous = request.cookies.get(name)
    if previous:
        await s.execute(
            delete(Access).where(Access.kind == kind, Access.digest == tag(previous))
        )
    s.add(
        Access(
            id=scope,
            tenant_id=tenant(request),
            kind=kind,
            operator_id=operator,
            chat_id=chat,
            digest=tag(token),
            expires=now() + timedelta(seconds=lifespan),
        )
    )
    response.set_cookie(
        name,
        token,
        max_age=lifespan,
        httponly=True,
        secure=request.app.state.config.web_origin.startswith("https:"),
        samesite="strict",
        path="/api/" + kind,
    )
    return scope


async def access(request: Request, kind: str) -> Access:
    token = request.cookies.get("relay_" + kind)
    if not token:
        raise HTTPException(401)
    async with database(request).transaction() as s:
        row = await s.scalar(
            select(Access)
            .join(Tenant)
            .where(
                Access.digest == tag(token),
                Access.kind == kind,
                Access.tenant_id == tenant(request),
                Access.expires > now(),
                Tenant.active,
                Tenant.kind != "eval",
            )
        )
        if not row:
            raise HTTPException(401)
        return row


async def operator(request: Request) -> Operator:
    row = await access(request, "ops")
    async with database(request).transaction() as s:
        user = await s.get(Operator, row.operator_id)
        if not user or not user.active or user.tenant_id != row.tenant_id:
            raise HTTPException(403)
        return user


type Json = dict[str, object]
User = Annotated[Operator, Depends(operator)]


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=1, max_length=256)


@router.post("/ops/login")
async def login(request: Request, response: Response, body: Login) -> Json:
    tid = tenant(request)
    async with database(request).transaction() as s:
        u = await s.scalar(
            select(Operator)
            .join(Tenant)
            .where(
                Operator.username == body.username.strip().lower(),
                Operator.tenant_id == tid,
                Operator.active,
                Tenant.active,
                Tenant.kind != "eval",
            )
            .with_for_update(of=Operator)
        )
        if u and u.blocked and u.blocked > now():
            raise HTTPException(429)
        digest = u.credential if u else bytes(48)
        calculated = await asyncio.to_thread(
            password_hash, body.password.get_secret_value(), digest[:16]
        )
        if u and hmac.compare_digest(calculated, digest):
            u.failures = 0
            u.blocked = None
            await issue(s, request, response, "ops", operator=u.id)
            return {"ok": True}
        if u:
            u.failures += 1
            if u.failures >= 5:
                u.blocked = now() + timedelta(minutes=5)
                u.failures = 0
    raise HTTPException(401)


@router.post("/ops/logout")
async def logout(request: Request, response: Response) -> Json:
    async with database(request).transaction() as s:
        await s.execute(
            delete(Access).where(
                Access.digest == tag(request.cookies.get("relay_ops", "")), Access.kind == "ops"
            )
        )
    response.delete_cookie("relay_ops", path="/api/ops")
    return {"ok": True}


class Invite(BaseModel):
    token: SecretStr = Field(min_length=32, max_length=100)


@router.post("/chat/exchange")
async def exchange(request: Request, response: Response, body: Invite) -> Json:
    async with database(request).transaction() as s:
        cid = await s.scalar(
            delete(Access)
            .where(
                Access.kind == "invite",
                Access.tenant_id == tenant(request),
                Access.expires > now(),
                Access.digest == tag(body.token.get_secret_value()),
            )
            .returning(Access.chat_id)
        )
        if not cid:
            raise HTTPException(401)
        scope = await issue(s, request, response, "chat", chat=cid)
        return {"scope": str(scope)}
