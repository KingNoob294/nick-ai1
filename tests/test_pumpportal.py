from datetime import datetime, timezone

import pytest

from nick_ai.hunter.pumpportal import PumpPortalPayloadError, parse_new_token


def test_parse_new_token_maps_only_identity_fields():
    observed = datetime(2026, 12, 25, tzinfo=timezone.utc)
    event = parse_new_token(
        {"mint": "mint-123", "name": "Example", "symbol": "EX", "signature": "sig-1",
         "marketCapSol": 100},
        observed,
    )
    assert event.token_address == "mint-123"
    assert event.name == "Example"
    assert event.symbol == "EX"
    assert event.event_id == "sig-1"
    assert event.source == "pumpportal_unofficial"
    assert event.event_type == "token_created"
    assert event.market_cap_usd is None


def test_parse_new_token_rejects_missing_mint():
    with pytest.raises(PumpPortalPayloadError):
        parse_new_token({"name": "No mint"}, datetime.now(timezone.utc))


def test_parse_new_token_does_not_accept_non_object():
    with pytest.raises(PumpPortalPayloadError):
        parse_new_token("not-json", datetime.now(timezone.utc))
