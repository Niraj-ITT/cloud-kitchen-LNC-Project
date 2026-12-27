from dataclasses import dataclass

from apps.common.errors import KitchenError


class NoDeliveryPartnerAvailableError(KitchenError):
    code = "NO_PARTNER_AVAILABLE"
    http_status = 409


@dataclass(frozen=True)
class PartnerCandidate:
    partner_id: int
    zone_id: int
    availability: str
    active_deliveries: int


class LeastLoadedInZone:
    def choose(
        self,
        candidates: list[PartnerCandidate],
        zone_id: int,
        neighbor_zone_id: int | None,
        max_active: int,
    ) -> int:
        chosen = self._best_in_zone(candidates, zone_id, max_active)
        if chosen is not None:
            return chosen
        if neighbor_zone_id is not None:
            chosen = self._best_in_zone(candidates, neighbor_zone_id, max_active)
            if chosen is not None:
                return chosen
        raise NoDeliveryPartnerAvailableError(
            f"No available delivery partner for zone {zone_id} or its neighbor."
        )

    def _best_in_zone(
        self, candidates: list[PartnerCandidate], zone_id: int, max_active: int
    ) -> int | None:
        eligible = [
            c
            for c in candidates
            if c.zone_id == zone_id
            and c.availability == "AVAILABLE"
            and c.active_deliveries < max_active
        ]
        if not eligible:
            return None
        eligible.sort(key=lambda c: (c.active_deliveries, c.partner_id))
        return eligible[0].partner_id
