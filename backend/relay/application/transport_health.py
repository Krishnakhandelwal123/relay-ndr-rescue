"""Internal tenant-scoped projection. It makes no remote calls."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select

from relay.integrations.tms import TMS
from relay.persistence.quota import Health
from relay.persistence.transport import Operation, Scan


@dataclass(frozen=True)
class TransportHealth:
    budget: Health
    last_complete_open_scan: datetime | None
    next_page: int
    awaiting_evidence: int
    manual_review: int


async def transport_health(client: TMS) -> TransportHealth:
    budget = await client.limit.health()
    async with client.limit.db.transaction() as s:
        scan = await s.scalar(
            select(Scan).where(Scan.tenant_id == client.tenant, Scan.feed == "open")
        )
        rows = await s.execute(
            select(Operation.state, func.count())
            .where(Operation.tenant_id == client.tenant)
            .group_by(Operation.state)
        )
        counts = {state: count for state, count in rows}
        return TransportHealth(
            budget,
            scan.completed if scan else None,
            scan.page if scan else 1,
            counts.get("executing", 0) + counts.get("verification_required", 0),
            counts.get("manual_review", 0),
        )
