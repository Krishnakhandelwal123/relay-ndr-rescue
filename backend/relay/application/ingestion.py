"""Leased, resumable page transactions. No opening or customer side effects."""

import asyncio
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from relay.integrations.tms import TMS, Fault, Feed, Report
from relay.persistence.models import Brand, Customer, Ndr, Shipment, Tenant
from relay.persistence.transport import Event, Scan
from relay.security.vault import Vault


class Intake:
    def __init__(self, tms: TMS, vault: Vault):
        if vault.tenant != tms.tenant:
            raise PermissionError("wrong scope")
        self.tenant = vault.tenant
        self.vault = vault
        self.db = tms.limit.db
        self.tms = tms

    async def poll(
        self, feed: Feed = "open", *, max_pages: int = 100, deadline: float = 360
    ) -> int:
        if feed not in ("open", "closed"):
            raise ValueError("invalid feed")
        t = self.tenant
        async with self.db.transaction() as s:
            await s.execute(
                insert(Scan).values(tenant_id=t, feed=feed).on_conflict_do_nothing()
            )
            scan = await s.scalar(
                select(Scan).where(Scan.tenant_id == t, Scan.feed == feed).with_for_update()
            )
            assert scan
            now = (await s.execute(select(func.clock_timestamp()))).scalar_one()
            if scan.lease_until and scan.lease_until > now:
                return 0
            scan.lease_until = now + timedelta(seconds=90)
            scan.generation += 1
            page, gen, sid = scan.page, scan.generation, scan.id
        count = 0
        try:
            async with asyncio.timeout(deadline):
                for _ in range(max_pages):
                    part = await self.tms.page(page, feed)
                    async with self.db.transaction() as s:
                        current = await s.get(Scan, sid, with_for_update=True)
                        if not current or current.generation != gen:
                            raise Fault("lease_lost")
                        await self.store(s, part.data, feed)
                        count += len(part.data)
                        current.page = page = part.next_page or 1
                        now = (await s.execute(select(func.clock_timestamp()))).scalar_one()
                        if part.next_page is None:
                            current.completed = now
                            return count
                        current.lease_until = now + timedelta(seconds=90)
            return count
        finally:
            async with self.db.transaction() as s:
                current = await s.get(Scan, sid, with_for_update=True)
                if current and current.generation == gen:
                    current.lease_until = None

    async def store(self, s: AsyncSession, items: list[Report], feed: Feed) -> None:
        t = self.tenant
        tenant = await s.get(Tenant, t, with_for_update=True)
        if not tenant or not tenant.active:
            raise PermissionError("inactive tenant")
        tag = self.vault.tag
        # A changed secret would silently generate different dedupe tags. Verify
        # the existing tenant namespace before admitting another page.
        anchor = await s.scalar(select(Shipment).where(Shipment.tenant_id == t).limit(1))
        if anchor:
            identity = self.vault.open(f"awb:{anchor.id}", anchor.awb_value_enc).decode()
            if tag("awb", identity) != anchor.awb_tag:
                raise Fault("identity_mismatch")
        brands = {
            b.external_name: b
            for b in await s.scalars(
                select(Brand).where(
                    Brand.tenant_id == t, Brand.external_name.in_([r.brand for r in items])
                )
            )
        }
        customers = {
            c.contact_tag: c
            for c in await s.scalars(
                select(Customer).where(
                    Customer.tenant_id == t,
                    Customer.contact_tag.in_([tag("phone", r.customer.phone) for r in items]),
                )
            )
        }
        shipments = {
            a.awb_tag: a
            for a in await s.scalars(
                select(Shipment).where(
                    Shipment.tenant_id == t,
                    Shipment.awb_tag.in_([tag("awb", r.awb) for r in items]),
                )
            )
        }
        reports = {
            n.external_id_tag: n
            for n in await s.scalars(
                select(Ndr)
                .where(
                    Ndr.tenant_id == t,
                    Ndr.external_id_tag.in_([tag("ndr", r.ndr_id) for r in items]),
                )
                .with_for_update()
            )
        }
        duplicates = (
            set(
                await s.scalars(
                    select(Event.ndr_id).where(
                        Event.tenant_id == t,
                        Event.event == "duplicate_detected",
                        Event.ndr_id.in_([item.id for item in reports.values()]),
                    )
                )
            )
            if reports
            else set()
        )
        timeline = []
        for r in items:
            brand = brands.setdefault(
                r.brand, Brand(tenant_id=t, id=uuid4(), external_name=r.brand)
            )
            contact = tag("phone", r.customer.phone)
            customer = customers.setdefault(
                contact, Customer(id=uuid4(), tenant_id=t, contact_tag=contact)
            )
            awb = tag("awb", r.awb)
            if awb not in shipments:
                sid = uuid4()
                shipments[awb] = Shipment(
                    id=sid,
                    tenant_id=t,
                    awb_tag=awb,
                    customer_id=customer.id,
                    brand_id=brand.id,
                    awb_value_enc=self.vault.seal(f"awb:{sid}", r.awb.encode()),
                )
            shipment = shipments[awb]
            if shipment.brand_id != brand.id or shipment.customer_id != customer.id:
                raise Fault("shipment_conflict")
            ext = tag("ndr", r.ndr_id)
            status = "closed" if feed == "closed" or r.status == "closed" else "open"
            if ext in reports:
                old = reports[ext]
                if old.shipment_id != shipment.id:
                    raise Fault("event_conflict")
                if old.id not in duplicates:
                    duplicates.add(old.id)
                    timeline.append(
                        Event(
                            tenant_id=t,
                            shipment_id=shipment.id,
                            ndr_id=old.id,
                            event="duplicate_detected",
                        )
                    )
                if status == "closed" and old.status != "closed":
                    old.status = "closed"
                    timeline.append(
                        Event(
                            tenant_id=t,
                            shipment_id=shipment.id,
                            ndr_id=old.id,
                            event="ndr_closed",
                        )
                    )
                continue
            nid = uuid4()
            reports[ext] = Ndr(
                id=nid,
                tenant_id=t,
                shipment_id=shipment.id,
                external_id_tag=ext,
                source_id_enc=self.vault.seal(f"ndr:{nid}", r.ndr_id.encode()),
                preferred_language=r.customer.preferred_language,
                reason=r.reason_code,
                attempt_no=r.attempt_no,
                attempted_at=r.attempted_at,
                status=status,
            )
            timeline.append(
                Event(
                    tenant_id=t,
                    shipment_id=shipment.id,
                    ndr_id=nid,
                    event="ndr_ingested",
                    detail=status,
                )
            )
        for rows in (
            brands.values(),
            customers.values(),
            shipments.values(),
            reports.values(),
            timeline,
        ):
            s.add_all(rows)
            await s.flush()
