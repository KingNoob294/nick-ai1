import asyncio
import json

from nick_ai.hunter.solana_pumpfun import (
    PUMP_PROGRAM_ID,
    extract_created_mint,
    is_pumpfun_create_notification,
    run_pumpfun_solana_stream,
)
from nick_ai.hunter.store import MarketEventStore


def test_only_successful_create_logs_are_accepted():
    valid = {"params": {"result": {"value": {"err": None, "logs": ["Program log: Instruction: CreateV2"]}}}}
    failed = {"params": {"result": {"value": {"err": {"InstructionError": []}, "logs": ["Program log: Instruction: Create"]}}}}
    unrelated = {"params": {"result": {"value": {"err": None, "logs": ["Program log: Instruction: Buy"]}}}}
    assert is_pumpfun_create_notification(valid)
    assert not is_pumpfun_create_notification(failed)
    assert not is_pumpfun_create_notification(unrelated)


def test_extract_mint_from_first_create_instruction_account():
    mint = "MintPublicKeyExample"
    tx = {"result": {"transaction": {"message": {
        "accountKeys": [mint, "authority", PUMP_PROGRAM_ID],
        "instructions": [{"programId": PUMP_PROGRAM_ID, "accounts": [mint, "authority"]}],
    }}}}
    assert extract_created_mint(tx, "sig") == mint


def test_extract_mint_from_compiled_instruction_indices():
    mint = "MintPublicKeyExample"
    tx = {"result": {"transaction": {"message": {
        "accountKeys": [mint, "authority", PUMP_PROGRAM_ID],
        "instructions": [{"programIdIndex": 2, "accounts": [0, 1]}],
    }}}}
    assert extract_created_mint(tx, "sig") == mint


def test_stream_uses_solana_logs_subscription_and_stores_pumpfun_event():
    async def scenario():
        stop = asyncio.Event()
        store = MarketEventStore()
        sent = []
        statuses = []

        class Socket:
            def __init__(self):
                self.messages = iter([
                    json.dumps({"jsonrpc": "2.0", "id": 1, "result": 99}),
                    json.dumps({"params": {"result": {"value": {
                        "err": None,
                        "signature": "pumpfun-create-signature",
                        "logs": ["Program log: Instruction: CreateV2"],
                    }}}}),
                ])

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return None

            async def send(self, value):
                sent.append(json.loads(value))

            async def recv(self):
                return next(self.messages)

            def __aiter__(self):
                return self

            async def __anext__(self):
                try:
                    return next(self.messages)
                except StopIteration:
                    stop.set()
                    raise StopAsyncIteration

        socket = Socket()
        def connect(url, **kwargs):
            assert url == "wss://api.mainnet.solana.com"
            return socket

        tx = {"result": {"transaction": {"message": {
            "accountKeys": ["mint-from-pump", "authority", PUMP_PROGRAM_ID],
            "instructions": [{"programId": PUMP_PROGRAM_ID, "accounts": ["mint-from-pump", "authority"]}],
        }}}}

        await run_pumpfun_solana_stream(
            store, stop, lambda state, timestamp: statuses.append(state),
            connect=connect, transaction_fetcher=lambda signature: tx,
        )
        events = store.latest()
        assert len(events) == 1
        assert events[0].token_address == "mint-from-pump"
        assert events[0].event_id == "pumpfun-create-signature"
        assert events[0].source.startswith("pumpfun_solana_rpc")
        assert sent[0]["method"] == "logsSubscribe"
        assert sent[0]["params"][0]["mentions"] == [PUMP_PROGRAM_ID]
        assert events[0].event_type == "token_created"
        assert "connected" in statuses

    asyncio.run(scenario())


def test_extract_created_mint_from_inner_instruction_and_loaded_address():
    mint = "MintFromLookupTable"
    tx = {"result": {
        "transaction": {"message": {
            "accountKeys": ["payer", PUMP_PROGRAM_ID],
            "instructions": [],
        }},
        "meta": {
            "loadedAddresses": {"writable": [mint], "readonly": []},
            "innerInstructions": [{
                "index": 0,
                "instructions": [{
                    "programId": PUMP_PROGRAM_ID,
                    "accounts": [0, 1, 2],
                }],
            }],
        },
    }}
    assert extract_created_mint(tx, "inner-create") == "payer"
