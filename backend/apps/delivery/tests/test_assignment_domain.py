import pytest

from apps.delivery.domain.assignment import (
    LeastLoadedInZone,
    NoDeliveryPartnerAvailableError,
    PartnerCandidate,
)


def test_least_loaded_picks_available_partner_with_fewest_active():
    candidates = [
        PartnerCandidate(partner_id=1, zone_id=10, availability="AVAILABLE", active_deliveries=2),
        PartnerCandidate(partner_id=2, zone_id=10, availability="AVAILABLE", active_deliveries=1),
        PartnerCandidate(partner_id=3, zone_id=10, availability="OFFLINE", active_deliveries=0),
    ]

    chosen = LeastLoadedInZone().choose(candidates, zone_id=10, neighbor_zone_id=None, max_active=3)

    assert chosen == 2


def test_sc_29_partner_at_max_active_deliveries_is_skipped():
    candidates = [
        PartnerCandidate(partner_id=1, zone_id=10, availability="AVAILABLE", active_deliveries=3),
    ]

    with pytest.raises(NoDeliveryPartnerAvailableError):
        LeastLoadedInZone().choose(candidates, zone_id=10, neighbor_zone_id=None, max_active=3)


def test_least_loaded_falls_back_to_neighbor_zone():
    candidates = [
        PartnerCandidate(partner_id=1, zone_id=10, availability="AVAILABLE", active_deliveries=3),
        PartnerCandidate(partner_id=2, zone_id=20, availability="AVAILABLE", active_deliveries=1),
    ]

    chosen = LeastLoadedInZone().choose(candidates, zone_id=10, neighbor_zone_id=20, max_active=3)

    assert chosen == 2
