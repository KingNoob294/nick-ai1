"""Read-only Pump.fun discovery through the public Solana RPC.

This adapter listens for transactions mentioning the official Pump program,
then resolves successful Create/CreateV2 transactions to their mint account.
It never submits transactions or requests wallet credentials.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from urllib.request import Request, urlopen

import websockets

from .models import MarketEvent
from .store import MarketEventStore
from .market_data import enrich_market_event
from .whale_tracker import RpcTransactionManager

LOGGER = logging.getLogger(__name__)
PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
DEFAULT_HTTP_URL = "https://api.mainnet.solana.com"
DEFAULT_WS_URL = "wss://api.mainnet.solana.com"


def is_pumpfun_create_notification(notification: dict[str, Any]) -> bool:
    """Return true only for successful Pump.fun Create/CreateV2 log notices."""
    params = notification.get("params")
    result = params.get("result") if isinstance(params, dict) else None
    value = result.get("value") if isinstance(result, dict) else None
    if not isinstance(value, dict) or value.get("err") is not None:
        return False
    logs = value.get("logs")
    if not isinstance(logs, list):
        return False
    return any(
        isinstance(line, str)
        and ("Instruction: Create" in line or "Instruction: CreateV2" in line)
        for line in logs
    )


def extract_created_mint(transaction: dict[str, Any], signature: str) -> str | None:
    """Extract the mint from the documented first account of Create/CreateV2."""
    result = transaction.get("result") if isinstance(transaction, dict) else None
    if not isinstance(result, dict):
        return None
    tx = result.get("transaction")
    message = tx.get("message") if isinstance(tx, dict) else None
    if not isinstance(message, dict):
        return None
    account_keys = list(message.get("accountKeys", [])) if isinstance(message.get("accountKeys", []), list) else []
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    loaded = meta.get("loadedAddresses") if isinstance(meta.get("loadedAddresses"), dict) else {}
    account_keys.extend(loaded.get("writable", []) if isinstance(loaded.get("writable", []), list) else [])
    account_keys.extend(loaded.get("readonly", []) if isinstance(loaded.get("readonly", []), list) else [])
    instructions = message.get("instructions", [])
    if not isinstance(instructions, list):
        return None
    all_instructions = list(instructions)
    inner_groups = meta.get("innerInstructions", [])
    if isinstance(inner_groups, list):
        for group in inner_groups:
            if isinstance(group, dict) and isinstance(group.get("instructions"), list):
                all_instructions.extend(group["instructions"])

    def key_at(index: Any) -> str | None:
        if isinstance(index, str):
            return index
        if isinstance(index, int) and 0 <= index < len(account_keys):
            item = account_keys[index]
            return item.get("pubkey") if isinstance(item, dict) else item if isinstance(item, str) else None
        return None

    for instruction in all_instructions:
        if not isinstance(instruction, dict):
            continue
        program_id = instruction.get("programId")
        if program_id is None and isinstance(instruction.get("programIdIndex"), int):
            program_id = key_at(instruction["programIdIndex"])
        if program_id != PUMP_PROGRAM_ID:
            continue
        accounts = instruction.get("accounts")
        if isinstance(accounts, list) and accounts:
            mint = key_at(accounts[0])
            if isinstance(mint, str) and mint:
                return mint
    return None


def fetch_transaction(signature: str, *, http_url: str | None = None, timeout: float = 6.0) -> dict[str, Any]:
    """Fetch one confirmed transaction using read-only Solana JSON-RPC."""
    url = http_url or os.getenv("SOLANA_RPC_HTTP_URL", DEFAULT_HTTP_URL)
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": signature,
        "method": "getTransaction",
        "params": [signature, {"encoding": "json", "commitment": "confirmed", "maxSupportedTransactionVersion": 1}],
    }).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": "application/json", "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload if isinstance(payload, dict) else {}


async def run_pumpfun_solana_stream(
    event_store: MarketEventStore,
    stop_event: asyncio.Event,
    status_callback: Callable[[str, datetime | None], None],
    *,
    connect: Callable[..., Any] | None = None,
    transaction_fetcher: Callable[[str], dict[str, Any]] = fetch_transaction,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    request_manager: RpcTransactionManager | None = None,
) -> None:
    """Subscribe to Pump.fun program logs and store only verified create mints."""
    websocket_connect = connect or websockets.connect
    request_manager = request_manager or RpcTransactionManager()
    ws_url = os.getenv("SOLANA_RPC_WS_URL", DEFAULT_WS_URL)
    backoff_seconds = 1
    while not stop_event.is_set():
        status_callback("connecting", None)
        try:
            async with websocket_connect(ws_url, ping_interval=20, ping_timeout=20, close_timeout=10) as websocket:
                await websocket.send(json.dumps({
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "logsSubscribe",
                    "params": [{"mentions": [PUMP_PROGRAM_ID]}, {"commitment": "confirmed"}],
                }))
                acknowledgement = json.loads(await websocket.recv())
                if "result" not in acknowledgement:
                    raise RuntimeError("Solana logsSubscribe was not acknowledged")
                status_callback("connected", None)
                backoff_seconds = 1
                async for raw_message in websocket:
                    if stop_event.is_set():
                        break
                    try:
                        notification = json.loads(raw_message)
                    except (json.JSONDecodeError, TypeError):
                        continue
                    if not is_pumpfun_create_notification(notification):
                        continue
                    params = notification.get("params", {})
                    result = params.get("result", {})
                    value = result.get("value", {})
                    signature = value.get("signature")
                    if not isinstance(signature, str) or not signature:
                        continue
                    try:
                        transaction = await request_manager.fetch(signature, transaction_fetcher, sleep)
                        mint = extract_created_mint(transaction, signature)
                        if not mint:
                            LOGGER.info("Pump.fun create log had no resolvable mint account")
                            continue
                        observed_at = datetime.now(timezone.utc)
                        event = MarketEvent(
                            event_id=signature,
                            token_address=mint,
                            source="pumpfun_solana_rpc",
                            observed_at=observed_at,
                            event_type="token_created",
                        )
                        try:
                            event = await asyncio.to_thread(enrich_market_event, event)
                        except Exception:
                            LOGGER.warning("Market enrichment failed; retaining Pump.fun mint", exc_info=True)
                        event_store.add(event)
                        status_callback("connected", observed_at)
                    except Exception:
                        LOGGER.warning("Could not resolve Pump.fun create transaction", exc_info=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            LOGGER.warning("Solana RPC log stream disconnected; retrying", exc_info=True)
            status_callback("disconnected", None)
        if stop_event.is_set():
            break
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=backoff_seconds)
        except asyncio.TimeoutError:
            pass
        backoff_seconds = min(backoff_seconds * 2, 30)
    status_callback("disconnected", None)
