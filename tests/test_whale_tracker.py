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


def test_parser_extracts_buy_and_marks_whale_without_storing_wallet():
    event = parse_trade_observation(transaction_fixture(), "sig-buy", PUMP_PROGRAM_ID, whale_threshold_sol=5)
    assert event["token_address"] == "mint-token"
    assert event["side"] == "buy"
    assert event["quote_amount_sol"] == 6
    assert event["is_whale"] is True
    assert event["program"] == "pumpfun"
    assert "wallet" not in str(event).lower()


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
    assert "wallet-public-key" not in str(row)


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
