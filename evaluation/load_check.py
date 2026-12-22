"""Local-only test. Pass a private pilot NDR file, use an empty disposable _test DB."""

import asyncio
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
from integration.web_demo import demo
from replay import run
from sqlalchemy import event, func, select

from relay.application.ingestion import Intake
from relay.integrations.tms import Report
from relay.persistence.models import Ndr
from relay.security.vault import Vault


def summarize(name, values):
    values = sorted(values)
    print(
        name,
        len(values),
        "p50/p95/p99 ms",
        [round(values[(len(values) * q - 1) // 100], 1) for q in (50, 95, 99)],
        flush=True,
    )


async def main():
    data = await asyncio.to_thread(Path(os.environ["RELAY_NDR_FILE"]).read_bytes)
    rows = [Report.model_validate_json(line) for line in data.splitlines()]
    assert len(rows) == 2000
    password = uuid4().hex
    app, _, _ = await demo(password, True)
    cfg = app.state.config
    tid = cfg.tms_tenant_id
    vault = Vault(tid, bytes.fromhex(cfg.tms_vault_hex.get_secret_value()))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url=cfg.web_origin + "/api/",
            headers={"Origin": cfg.web_origin, "X-Relay": "browser"},
        ) as web,
    ):
        db = app.state.database
        sql = []
        pool = []

        @event.listens_for(db.engine.sync_engine, "before_cursor_execute")
        def start(conn, cursor, statement, parameters, context, many):
            context.started = perf_counter()

        @event.listens_for(db.engine.sync_engine, "after_cursor_execute")
        def end(conn, cursor, statement, parameters, context, many):
            sql.append((perf_counter() - context.started) * 1000)
            pool.append(db.engine.sync_engine.pool.checkedout())

        async with app.state.pilot_client(db, tid, cfg.tms_api_key) as tms:
            intake = Intake(tms, vault)
            for iteration in range(2):
                t = perf_counter()
                for i in range(0, len(rows), 50):
                    async with db.transaction() as s:
                        await intake.store(s, rows[i : i + 50], "open")
                elapsed = perf_counter() - t
                async with db.transaction() as s:
                    n = await s.scalar(
                        select(func.count()).select_from(Ndr).where(Ndr.tenant_id == tid)
                    )
                print(
                    "pass",
                    iteration + 1,
                    round(elapsed, 2),
                    "s",
                    round(2000 / elapsed, 1),
                    "rows/s",
                    n - 20,
                    "pilot rows",
                    flush=True,
                )
                assert n == 2020
        summarize("ingestion SQL", sql)
        sql.clear()
        login = await web.post(
            "ops/login", json={"username": "lead" + tid.hex, "password": password}
        )
        login.raise_for_status()
        durations = []
        errors = []

        async def reader(i):
            for page in range(1, 11):
                t = perf_counter()
                res = await web.post(
                    "ops/cases", json={"page": page, "reason": "ADDRESS_ISSUE" if i % 2 else ""}
                )
                durations.append(1000 * (perf_counter() - t))
                if res.status_code != 200 or len(res.json()["items"]) > 15:
                    errors.append(res.status_code)

        started = perf_counter()
        results = await asyncio.gather(
            *(reader(i) for i in range(4)),
            *(run(db, {}, ["tomorrow evening", "yes", "yes"]) for _ in range(4)),
            *(run(db, {}, []) for _ in range(2)),
        )
        print(
            "mixed seconds",
            round(perf_counter() - started, 2),
            "errors",
            len(errors),
            "peak connections",
            max(pool),
        )
        summarize("queue", durations)
        summarize("mixed SQL", sql)
        summarize("turn", [ms for r in results[4:] for ms in r["times"]])
        print(
            "effects",
            [r["effects"] for r in results[4:]],
            "silence escalations",
            sum(r["escalated"] for r in results[8:]),
        )
        overview = (await web.post("ops/overview", json={})).json()
        print("unopened", overview["events"] - overview["opened"], "overdue", overview["late"])
        assert not errors and all(r["effects"] == 1 for r in results[4:8])
        assert all(r["escalated"] and r["replies"] == ["reminder"] for r in results[8:])


if __name__ == "__main__":
    asyncio.run(main())
