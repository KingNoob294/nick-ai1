from nick_ai.hunter.whale_tracker import (
    PUMP_PROGRAM_ID,
    PUMPSWAP_PROGRAM_ID,
    WhaleActivityStore,
    parse_trade_observation,
)


def transaction_fixture(token_delta=200, wsol_delta=-6_000_000_000):
    wallet = "wallet-public-key"
    pre_token = {"owner": wallet, "mint": "mint-token", "uiTokenAmount": {"amount": "1000"}}
    post_token = {"owner": wallet, "mint": "mint-token", "uiTokenAmount": {"amount": str(1000 + token_delta)}}
    pre_wsol = {"owner": wallet, "mint": "So11111111111111111111111111111111111111112", "uiTokenAmount": {"amount": "10000000000"}}
    post_wsol = {"owner": wallet, "mint": "So11111111111111111111111111111111111111112", "uiTokenAmount": {"amount": str(10000000000 + wsol_delta)}}
    return {"result": {
        "transaction": {"message": {"accountKeys": [{"pubkey": wallet, "signer": True}]}},
        "meta": {"err": None, "preTokenBalances": [pre_token, pre_wsol],
                 "postTokenBalances": [post_token, post_wsol], "fee": 5000,
                 "preBalances": [20_000_000_000], "postBalances": [13_999_995_000]},
    }}


def test_parser_extracts_buy_and_identifies_public_trader_address():
    event = parse_trade_observation(transaction_fixture(), "sig-buy", PUMP_PROGRAM_ID, whale_threshold_sol=5)
    assert event["token_address"] == "mint-token"
    assert event["side"] == "buy"
    assert event["quote_amount_sol"] == 6
    assert event["is_whale"] is True
    assert event["program"] == "pumpfun"
    assert event["trader_address"] == "wallet-public-key"
    assert event["trader_identification_confidence"] == "high"


def test_parser_extracts_sell_from_negative_token_delta():
    event = parse_trade_observation(transaction_fixture(token_delta=-25, wsol_delta=2_000_000_000),
                                    "sig-sell", PUMPSWAP_PROGRAM_ID, whale_threshold_sol=5)
    assert event["side"] == "sell"
    assert event["quote_amount_sol"] == 2
    assert event["is_whale"] is False
    assert event["program"] == "pumpswap"


def test_whale_store_aggregates_by_token_only():
    store = WhaleActivityStore()
    buy = parse_trade_observation(transaction_fixture(), "sig-1", PUMP_PROGRAM_ID)
    sell = parse_trade_observation(transaction_fixture(-50, 2_000_000_000), "sig-2", PUMPSWAP_PROGRAM_ID)
    store.add(buy)
    store.add(sell)
    row = store.latest(1)[0]
    assert row["token_address"] == "mint-token"
    assert row["trades_observed"] == 2
    assert row["buy_count"] == 1
    assert row["sell_count"] == 1
    assert row["buy_volume_sol"] == 6
    assert row["sell_volume_sol"] == 2
    assert row["net_flow_sol"] == 4
    assert row["whale_buy_count"] == 1
    assert row["priced_trade_count"] == 2
    assert row["unpriced_trade_count"] == 0
    assert row["data_quality"] == "observed"
    assert row["quote_unit"] == "SOL"
    assert row["whale_trades"][0]["wallet_address"] == "wallet-public-key"


def test_native_sol_balance_change_is_not_misreported_as_trade_volume():
    tx = transaction_fixture(token_delta=200, wsol_delta=0)
    tx["result"]["meta"]["preTokenBalances"] = tx["result"]["meta"]["preTokenBalances"][:1]
    tx["result"]["meta"]["postTokenBalances"] = tx["result"]["meta"]["postTokenBalances"][:1]
    event = parse_trade_observation(tx, "sig-native-only", PUMP_PROGRAM_ID, whale_threshold_sol=5)
    assert event["side"] == "buy"
    assert event["quote_amount_sol"] is None
    assert event["quote_source"] == "unavailable"
    assert event["is_whale"] is False
    store = WhaleActivityStore()
    store.add(event)
    row = store.latest(1)[0]
    assert row["buy_volume_sol"] is None
    assert row["data_quality"] == "unavailable"
    assert row["unpriced_trade_count"] == 1



def test_whale_store_reports_rolling_entry_exit_flow_windows():
    from datetime import datetime, timedelta, timezone

    store = WhaleActivityStore()
    now = datetime.now(timezone.utc)
    def event(event_id, side, amount, minutes_ago, is_whale=False):
        return {
            "event_id": event_id, "token_address": "mint-window", "program": "pumpfun",
            "side": side, "quote_amount_sol": amount, "quote_source": "wrapped_sol_balance_delta",
            "is_whale": is_whale,
            "observed_at": (now - timedelta(minutes=minutes_ago)).isoformat(),
        }

    store.add(event("b1", "buy", 8.0, 2, True))
    store.add(event("s1", "sell", 3.0, 4, False))
    store.add(event("b2", "buy", 20.0, 9, True))
    store.add(event("s2", "sell", 4.0, 20, False))

    row = store.latest(1)[0]
    five = row["flow_5m"]
    assert five["buy_volume_sol"] == 8.0
    assert five["sell_volume_sol"] == 3.0
    assert five["net_flow_sol"] == 5.0
    assert five["flow_direction"] == "inflow"
    assert five["buy_pressure_pct"] == round(8 / 11 * 100, 1)
    assert five["whale_buy_count"] == 1
    fifteen = row["flow_15m"]
    assert fifteen["buy_volume_sol"] == 28.0
    assert fifteen["sell_volume_sol"] == 3.0
    assert fifteen["net_flow_sol"] == 25.0
    assert fifteen["trades_observed"] == 3


def test_whale_flow_window_keeps_unpriced_volume_unknown():
    from datetime import datetime, timezone

    store = WhaleActivityStore()
    store.add({
        "event_id": "unpriced", "token_address": "mint-unpriced", "program": "pumpfun",
        "side": "buy", "quote_amount_sol": None, "quote_source": "unavailable",
        "is_whale": False, "observed_at": datetime.now(timezone.utc).isoformat(),
    })
    flow = store.latest(1)[0]["flow_5m"]
    assert flow["trades_observed"] == 1
    assert flow["buy_count"] == 1
    assert flow["buy_volume_sol"] is None
    assert flow["net_flow_sol"] is None
    assert flow["flow_direction"] == "unknown"



def test_fee_payer_is_not_mistaken_for_the_trader():
    tx = transaction_fixture()
    tx["result"]["transaction"]["message"]["accountKeys"].insert(
        0, {"pubkey": "fee-payer-address", "signer": True}
    )
    event = parse_trade_observation(tx, "sig-fee-payer", PUMP_PROGRAM_ID, whale_threshold_sol=5)
    assert event["trader_address"] == "wallet-public-key"
    assert event["trader_address"] != "fee-payer-address"


def test_ambiguous_multiple_signer_token_changes_are_not_attributed():
    tx = transaction_fixture()
    other = "second-trader"
    tx["result"]["transaction"]["message"]["accountKeys"].append(
        {"pubkey": other, "signer": True}
    )
    tx["result"]["meta"]["preTokenBalances"].append({
        "owner": other, "mint": "another-mint",
        "uiTokenAmount": {"amount": "10"},
    })
    tx["result"]["meta"]["postTokenBalances"].append({
        "owner": other, "mint": "another-mint",
        "uiTokenAmount": {"amount": "20"},
    })
    event = parse_trade_observation(tx, "sig-ambiguous", PUMP_PROGRAM_ID)
    assert event is None
