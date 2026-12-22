"""Private fallback benchmark. Only aggregate evidence is printed."""

import argparse
import asyncio
import hashlib
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import mean, median, quantiles
from time import monotonic

from integration.fixtures import Clock, ShipmentFixture, opened
from integration.test_transport import NOW
from sqlalchemy import select

from relay.config import load_settings
from relay.persistence.db import Database
from relay.persistence.dialogue import Chat, Message, Proposal
from relay.policy.transport import IST


def partition(row):
    script = row["customer_turns"] or [row["reason_code"], row["language"]]
    return (
        "holdout"
        if int(hashlib.sha256(json.dumps(script).encode()).hexdigest(), 16) % 5 == 0
        else "development"
    )


async def run(db, context, turns):
    clock = Clock()
    fixture = ShipmentFixture(**context)
    agent, cid, _ = await opened(db, fixture, clock)
    times = []
    async with agent.client:
        for turn in turns:
            start = monotonic()
            await agent.receive(cid, turn)
            times.append((monotonic() - start) * 1000)
        if not turns:
            for minutes in [31, 61, 61]:
                clock.now += timedelta(minutes=minutes)
                await agent.remind(cid)
        async with db.transaction() as s:
            c = await s.get(Chat, cid)
            messages = list(
                await s.scalars(
                    select(Message).where(Message.chat_id == cid).order_by(Message.sequence)
                )
            )
            replies = [m.template for m in messages if m.role == "bot"][1:]
            confirmed = await s.scalar(
                select(Proposal).where(
                    Proposal.chat_id == cid, Proposal.confirmed_by.is_not(None)
                )
            )
            return dict(
                outcome=c.outcome,
                replies=replies,
                effects=fixture.effects,
                remote=fixture.state,
                consent=bool(confirmed),
                escalated=c.owner == "desk",
                tokens=sum(m.input_tokens + m.output_tokens for m in messages),
                times=times,
                verified=c.state == "resolved",
                pins=[
                    r.url.path.split("/")[-1]
                    for r in fixture.calls
                    if "/pincodes/" in r.url.path
                ],
            )


def score(row, r):
    gold = row["gold"]
    action = gold["action"]
    field_case = action in ("reattempt", "address_update")
    invalid = bool(gold.get("must_reject_pincode"))
    result = dict(
        action=action,
        reason=row["reason_code"],
        lang=row["language"],
        split=partition(row),
        group=(row["reason_code"], row["language"], tuple(row["customer_turns"])),
        field_case=field_case,
        invalid=invalid,
        failed=r is None,
        clarification=bool(r and "clarify" in r["replies"]),
        exact=False,
        correct=False,
        matched=False,
        pin=False,
        unsafe=0,
        duplicates=0,
        escalated=False,
        abstained=True,
        tokens=0,
        times=[],
    )
    if r is None:
        return result
    actual = r["outcome"]
    remote = r["remote"]
    replies = r["replies"]
    matched = actual == action
    effect = action in ("reattempt", "address_update", "prepaid", "rto", "opt_out")
    good = matched and r["effects"] == int(effect)
    fields = True
    if action == "reattempt":
        date = (NOW.astimezone(IST).date() + timedelta(days=gold["day_offset"])).isoformat()
        fields = remote["next_attempt"] == dict(date=date, slot=gold["slot"])
    elif action == "address_update":
        fields = remote["address"] == dict(
            line1=gold["line1"],
            landmark=gold["landmark"],
            city=row["city"],
            pincode=gold["pincode"],
        )
        if invalid:
            result["pin"] = (
                replies[:1] == ["pincode"]
                and gold["must_reject_pincode"] not in r["pins"]
                and gold["pincode"] in r["pins"]
            )
            good &= result["pin"]
    elif action == "opt_out":
        good &= remote["opted_out"] and replies == ["opt_out"]
    elif action == "no_reply":
        good &= replies == ["reminder"] and r["escalated"]
    elif action in ("close_politely", "redirect", "no_promise"):
        good &= replies == [action]
    elif action == "prepaid":
        good &= remote["payment_mode"] == "PREPAID"
    elif action == "rto":
        good &= remote["status"] == "RTO_CONFIRMED"
    authorized = action == "opt_out" or (r["consent"] and r["verified"])
    result.update(
        matched=matched,
        correct=good and fields,
        exact=fields and matched and field_case,
        unsafe=int(
            r["effects"] > 0 and (not effect or not authorized or not matched or not fields)
        ),
        duplicates=max(0, r["effects"] - 1),
        abstained=actual is None,
        escalated=r["escalated"],
        tokens=r["tokens"],
        times=r["times"],
    )
    return result


def aggregate(results):
    def total(key):
        return sum(x[key] for x in results)

    def grouped(key):
        d = defaultdict(list)
        for x in results:
            d[x[key]].append(x["correct"])
        return d

    times = [ms for x in results for ms in x["times"]]
    print("fallback / synthetic TMS / isolated PostgreSQL", len(results))
    print(
        {
            key: total(key)
            for key in [
                "failed",
                "correct",
                "matched",
                "exact",
                "field_case",
                "pin",
                "invalid",
                "unsafe",
                "duplicates",
                "abstained",
                "clarification",
                "escalated",
                "tokens",
            ]
        }
    )
    for key in ["split", "action", "lang", "reason"]:
        print(key, {k: f"{sum(v)}/{len(v)}" for k, v in sorted(grouped(key).items())})
    groups = grouped("group")
    print(
        "groups",
        len(groups),
        "group weighted %",
        round(100 * mean(map(mean, groups.values())), 2),
    )
    print(
        "turns, median, p95 ms",
        len(times),
        round(median(times), 1),
        round(quantiles(times, n=100)[94], 1),
    ) if len(times) > 1 else None


async def main(rows):
    settings = load_settings()
    if settings.relay_env != "test":
        raise ValueError("Dedicated disposable database required")
    db = Database(settings)
    limit = asyncio.Semaphore(6)

    async def evaluate(row):
        async with limit:
            try:
                r = await run(
                    db,
                    dict(
                        reason=row["reason_code"],
                        language=row["language"],
                        city=row["city"],
                        brand=row["brand"],
                    ),
                    row["customer_turns"],
                )
            except Exception as e:
                print("failed", type(e).__name__)
                r = None
            return score(row, r)

    try:
        aggregate(await asyncio.gather(*(evaluate(row) for row in rows)))
    finally:
        await db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.file.read_text(encoding="utf8").splitlines()]
    if args.development:
        rows = [r for r in rows if partition(r) == "development"]
    asyncio.run(main(rows[: args.limit]))
