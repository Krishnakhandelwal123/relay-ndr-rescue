from typing import Protocol

from relay.domain import ShipmentRef


class ShipmentReader(Protocol):
    """Internal boundary. Provider response mapping awaits contract verification."""

    async def read_shipment(self, reference: ShipmentRef) -> object: ...
