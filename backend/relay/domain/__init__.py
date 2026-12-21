"""Domain values without framework dependencies."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ShipmentRef:
    tenant_id: UUID
    shipment_id: UUID
