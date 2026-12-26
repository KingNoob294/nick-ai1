"""Read-only Pump.fun/PumpSwap whale monitor with transaction-scoped public trader addresses.

Only uniquely matched signer-owned token balance changes are attributed. Addresses
are retained in a bounded in-memory trade buffer for whale alerts; no cross-token
wallet profiles or persistent wallet histories are created.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections import OrderedDict, deque
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Awaitable, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import websockets

LOGGER = logging.getLogger(__name__)
PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMPSWAP_PROGRAM_ID = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
WSOL_MINT = "So11111111111111111111111111111111111111112"
LAMPORTS_PER_SOL = 1_000_000_000
DEFAULT_HTTP_URL = "https://api.mainnet.solana.com"
DEFAULT_WS_URL = "wss://api.mainnet.solana.com"


def _amount(balance: Any) -> int | None:
    if not isinstance(balance, dict):
        return None
    token_amount = balance.get("uiTokenAmount")
    raw = token_amount.get("amount") if isinstance(token_amount, dict) else None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _owner(balance: Any) -> str | None:
    return balance.get("owner") if isinstance(balance, dict) and isinstance(balance.get("owner"), str) else None


def parse_trade_observation(
    transaction: dict[str, Any], signature: str, program: str, *, whale_threshold_sol: float = 5.0
) -> dict[str, Any] | None:
    """Parse a successful transaction into one privacy-minimized token observation."""
    result = transaction.get("result") if isinstance(transaction, dict) else None
    if not isinstance(result, dict):
        return None
    meta = result.get("meta")
    tx = result.get("transaction")
    message = tx.get("message") if isinstance(tx, dict) else None
    if not isinstance(meta, dict) or meta.get("err") is not None or not isinstance(message, dict):
        return None

    raw_keys = message.get("accountKeys", [])
    if not isinstance(raw_keys, list) or not raw_keys:
        return None
    # Only parsed account keys with explicit signer metadata are eligible.
    # Never assume accountKeys[0] is the trader: it may only be the fee payer.
    signers = {
        item.get("pubkey") for item in raw_keys
        if isinstance(item, dict) and item.get("signer") is True
        and isinstance(item.get("pubkey"), str)
    }
    if not signers:
        return None

    pre = meta.get("preTokenBalances") or []
    post = meta.get("postTokenBalances") or []
    if not isinstance(pre, list) or not isinstance(post, list):
        return None

    # Aggregate token balance deltas by actual token-account owner and mint.
    balances: dict[tuple[str, str], int] = {}
    for entries, direction in ((pre, -1), (post, 1)):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            owner, mint, amount = _owner(entry), entry.get("mint"), _amount(entry)
            if isinstance(owner, str) and isinstance(mint, str) and amount is not None:
                key = (owner, mint)
                balances[key] = balances.get(key, 0) + direction * amount

    # Candidate trader must be an explicit signer and own the changed token
    # account. The fee payer is not selected unless their token balance changed.
    token_deltas_by_owner: dict[str, list[tuple[str, int]]] = {}
    for (owner, mint), delta in balances.items():
        if owner in signers and mint != WSOL_MINT and delta != 0:
            token_deltas_by_owner.setdefault(owner, []).append((mint, delta))
    candidates = [
        (owner, mint, delta)
        for owner, changes in token_deltas_by_owner.items()
        for mint, delta in changes
    ]
    if len(candidates) != 1:
        # Multi-trader / multi-token transactions are ambiguous in this
        # simplified parser. Do not guess which public key is the trader.
        return None

    trader, mint, token_delta = candidates[0]
    wsol_delta = balances.get((trader, WSOL_MINT))
    quote_sol = None
    quote_source = "unavailable"
    if wsol_delta is not None and wsol_delta != 0:
        quote_sol = abs(wsol_delta) / LAMPORTS_PER_SOL
        quote_source = "wrapped_sol_balance_delta"

    side = "buy" if token_delta > 0 else "sell"
    threshold = max(0.0, float(whale_threshold_sol))
    is_whale = quote_source == "wrapped_sol_balance_delta" and quote_sol is not None and quote_sol >= threshold
    return {
        "event_id": signature,
        "signature": signature,
        "token_address": mint,
        "trader_address": trader,
        "trader_identification_confidence": "high" if quote_sol is not None else "medium",
        "program": "pumpfun" if program == PUMP_PROGRAM_ID else "pumpswap",
        "side": side,
        "token_amount_raw": abs(token_delta),
        "quote_amount_sol": quote_sol,
        "quote_source": quote_source,
        "is_whale": is_whale,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }


class RpcTransactionManager:
    """Bounded, shared RPC request gate with deduplication, TTL cache and 429 backoff."""

    def __init__(self, *, max_concurrency: int = 2, cache_ttl_seconds: float = 90.0,
                 max_cache_entries: int = 512, max_retries: int = 3) -> None:
        self._semaphore = asyncio.Semaphore(max(1, max_concurrency))
        self.cache_ttl_seconds = max(1.0, cache_ttl_seconds)
        self.max_cache_entries = max(1, max_cache_entries)
        self.max_retries = max(0, max_retries)
        self._cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._pending: dict[str, asyncio.Task[dict[str, Any]]] = {}
        self._metrics = {"requests": 0, "cache_hits": 0, "deduplicated": 0,
                         "rate_limited": 0, "retries": 0, "last_error": None}

    def stats(self) -> dict[str, Any]:
        return {**self._metrics, "max_concurrency": self._semaphore._value + len(getattr(self._semaphore, "_waiters", []) or [])}

    async def fetch(self, signature: str, fetcher: Callable[[str], dict[str, Any]],
                    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> dict[str, Any]:
        now = time.monotonic()
        cached = self._cache.get(signature)
        if cached and now - cached[0] < self.cache_ttl_seconds:
            self._metrics["cache_hits"] += 1
            self._cache.move_to_end(signature)
            return cached[1]
        if cached:
            self._cache.pop(signature, None)
        task = self._pending.get(signature)
        if task is not None:
            self._metrics["deduplicated"] += 1
        if task is None:
            task = asyncio.create_task(self._fetch_uncached(signature, fetcher, sleep))
            self._pending[signature] = task
            task.add_done_callback(lambda completed, key=signature: self._pending.pop(key, None))
        return await asyncio.shield(task)

    async def _fetch_uncached(self, signature: str, fetcher: Callable[[str], dict[str, Any]],
                              sleep: Callable[[float], Awaitable[None]]) -> dict[str, Any]:
        async with self._semaphore:
            for attempt in range(self.max_retries + 1):
                try:
                    self._metrics["requests"] += 1
                    result = await asyncio.to_thread(fetcher, signature)
                    self._metrics["last_error"] = None
                    if isinstance(result, dict):
                        self._cache[signature] = (time.monotonic(), result)
                        self._cache.move_to_end(signature)
                        while len(self._cache) > self.max_cache_entries:
                            self._cache.popitem(last=False)
                        return result
                    return {}
                except HTTPError as exc:
                    self._metrics["last_error"] = f"http_{exc.code}"
                    if exc.code == 429:
                        self._metrics["rate_limited"] += 1
                    retryable = exc.code == 429 or 500 <= exc.code < 600
                    if not retryable or attempt >= self.max_retries:
                        raise
                    retry_after = None
                    try:
                        retry_after = float(exc.headers.get("Retry-After"))
                    except (AttributeError, TypeError, ValueError):
                        pass
                    delay = min(30.0, max(0.5, retry_after if retry_after is not None
                                          else 1.0 * (2 ** attempt)))
                    self._metrics["retries"] += 1
                    LOGGER.warning("Solana RPC rate/temporary limit for transaction; retry %s/%s in %.1fs",
                                   attempt + 1, self.max_retries, delay)
                    await sleep(delay)
        return {}


class WhaleActivityStore:
    """Bounded token aggregates and recent whale trades; no cross-token wallet profiles."""

    def __init__(self, max_tokens: int = 1500, max_events_per_token: int = 300) -> None:
        self.max_tokens = max_tokens
        self.max_events_per_token = max_events_per_token
        self._items: dict[str, deque[dict[str, Any]]] = {}
        self._updated: dict[str, str] = {}
        self._lock = Lock()

    def add(self, observation: dict[str, Any]) -> None:
        mint = observation.get("token_address")
        if not isinstance(mint, str) or not mint:
            return
        with self._lock:
            if mint not in self._items:
                if len(self._items) >= self.max_tokens:
                    oldest = next(iter(self._items))
                    self._items.pop(oldest, None)
                    self._updated.pop(oldest, None)
                self._items[mint] = deque(maxlen=self.max_events_per_token)
            self._items[mint].append(dict(observation))
            self._updated[mint] = observation.get("observed_at", "")

    def latest(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = []
            for mint, events in self._items.items():
                values = list(events)
                buys = [e for e in values if e["side"] == "buy"]
                sells = [e for e in values if e["side"] == "sell"]
                priced = [e for e in values if isinstance(e.get("quote_amount_sol"), (int, float))]
                buy_sol = sum(e["quote_amount_sol"] for e in buys if isinstance(e.get("quote_amount_sol"), (int, float)))
                sell_sol = sum(e["quote_amount_sol"] for e in sells if isinstance(e.get("quote_amount_sol"), (int, float)))
                whale_buys = sum(1 for e in buys if e.get("is_whale"))
                whale_sells = sum(1 for e in sells if e.get("is_whale"))

                def summarize_window(minutes: int) -> dict[str, Any]:
                    cutoff = datetime.now(timezone.utc).timestamp() - minutes * 60
                    recent = []
                    for event in values:
                        try:
                            stamp = datetime.fromisoformat(event["observed_at"].replace("Z", "+00:00")).timestamp()
                        except (KeyError, TypeError, ValueError):
                            continue
                        if stamp >= cutoff:
                            recent.append(event)
                    recent_buys = [event for event in recent if event.get("side") == "buy"]
                    recent_sells = [event for event in recent if event.get("side") == "sell"]
                    recent_priced = [event for event in recent if isinstance(event.get("quote_amount_sol"), (int, float))]
                    recent_buy_sol = sum(event["quote_amount_sol"] for event in recent_buys
                                         if isinstance(event.get("quote_amount_sol"), (int, float)))
                    recent_sell_sol = sum(event["quote_amount_sol"] for event in recent_sells
                                          if isinstance(event.get("quote_amount_sol"), (int, float)))
                    has_volume = bool(recent_priced)
                    net = round(recent_buy_sol - recent_sell_sol, 9) if has_volume else None
                    total = recent_buy_sol + recent_sell_sol
                    return {
                        "window_minutes": minutes,
                        "trades_observed": len(recent),
                        "buy_count": len(recent_buys),
                        "sell_count": len(recent_sells),
                        "buy_volume_sol": round(recent_buy_sol, 9) if has_volume else None,
                        "sell_volume_sol": round(recent_sell_sol, 9) if has_volume else None,
                        "net_flow_sol": net,
                        "buy_pressure_pct": round(recent_buy_sol / total * 100, 1) if total > 0 else None,
                        "flow_direction": (
                            "inflow" if net is not None and net > 0
                            else "outflow" if net is not None and net < 0
                            else "balanced" if net is not None
                            else "unknown"
                        ),
                        "whale_buy_count": sum(1 for event in recent_buys if event.get("is_whale")),
                        "whale_sell_count": sum(1 for event in recent_sells if event.get("is_whale")),
                        "priced_trade_count": len(recent_priced),
                        "unpriced_trade_count": len(recent) - len(recent_priced),
                    }

                rows.append({
                    "token_address": mint,
                    "flow_5m": summarize_window(5),
                    "flow_15m": summarize_window(15),
                    "trades_observed": len(values),
                    "buy_count": len(buys),
                    "sell_count": len(sells),
                    "buy_volume_sol": round(buy_sol, 9) if priced else None,
                    "sell_volume_sol": round(sell_sol, 9) if priced else None,
                    "net_flow_sol": round(buy_sol - sell_sol, 9) if priced else None,
                    "whale_buy_count": whale_buys,
                    "whale_sell_count": whale_sells,
                    "largest_trade_sol": max((e["quote_amount_sol"] for e in priced), default=None),
                    "priced_trade_count": len(priced),
                    "unpriced_trade_count": len(values) - len(priced),
                    "last_trade_at": self._updated.get(mint),
                    "data_quality": (
                        "unavailable" if not priced
                        else "observed" if len(priced) == len(values)
                        else "partial"
                    ),
                    "quote_unit": "SOL",
                    "quote_source": "wrapped_sol_balance_delta" if priced else "unavailable",
                    "sources": sorted({e["program"] for e in values}),
                    "whale_trades": [
                        {
                            "wallet_address": event.get("trader_address"),
                            "wallet_identification_confidence": event.get("trader_identification_confidence"),
                            "side": event.get("side"),
                            "token_amount_raw": event.get("token_amount_raw"),
                            "quote_amount_sol": event.get("quote_amount_sol"),
                            "signature": event.get("signature", event.get("event_id")),
                            "observed_at": event.get("observed_at"),
                            "program": event.get("program"),
                        }
                        for event in reversed(values)
                        if event.get("is_whale") and event.get("trader_address")
                    ],
                })
            rows.sort(key=lambda item: item.get("last_trade_at") or "", reverse=True)
            return rows[:limit]

    def count(self) -> int:
        with self._lock:
            return sum(len(events) for events in self._items.values())


def fetch_transaction(signature: str, *, http_url: str | None = None, timeout: float = 6.0) -> dict[str, Any]:
    url = http_url or os.getenv("SOLANA_RPC_HTTP_URL", DEFAULT_HTTP_URL)
    body = json.dumps({
        "jsonrpc": "2.0", "id": signature, "method": "getTransaction",
        "params": [signature, {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 1}],
    }).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": "application/json", "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload if isinstance(payload, dict) else {}


async def run_program_trade_stream(
    program_id: str,
    activity_store: WhaleActivityStore,
    stop_event: asyncio.Event,
    status_callback: Callable[[str, str], None],
    *,
    connect: Callable[..., Any] | None = None,
    transaction_fetcher: Callable[[str], dict[str, Any]] = fetch_transaction,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    request_manager: RpcTransactionManager | None = None,
) -> None:
    websocket_connect = connect or websockets.connect
    ws_url = os.getenv("SOLANA_RPC_WS_URL", DEFAULT_WS_URL)
    request_manager = request_manager or RpcTransactionManager()
    backoff = 1
    while not stop_event.is_set():
        label = "pumpfun" if program_id == PUMP_PROGRAM_ID else "pumpswap"
        status_callback(label, "connecting")
        try:
            async with websocket_connect(ws_url, ping_interval=20, ping_timeout=20, close_timeout=10) as websocket:
                await websocket.send(json.dumps({
                    "jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                    "params": [{"mentions": [program_id]}, {"commitment": "confirmed"}],
                }))
                ack = json.loads(await websocket.recv())
                if "result" not in ack:
                    raise RuntimeError(f"{label} logsSubscribe was not acknowledged")
                status_callback(label, "connected")
                backoff = 1
                async for raw in websocket:
                    if stop_event.is_set():
                        break
                    try:
                        note = json.loads(raw)
                    except (json.JSONDecodeError, TypeError):
                        continue
                    params = note.get("params") if isinstance(note, dict) else None
                    result = params.get("result") if isinstance(params, dict) else None
                    value = result.get("value") if isinstance(result, dict) else None
                    if not isinstance(value, dict) or value.get("err") is not None:
                        continue
                    logs = value.get("logs")
                    if not isinstance(logs, list) or not any(
                        isinstance(line, str) and ("Instruction: Buy" in line or "Instruction: Sell" in line or "Instruction: Swap" in line)
                        for line in logs
                    ):
                        continue
                    signature = value.get("signature")
                    if not isinstance(signature, str) or not signature:
                        continue
                    try:
                        tx = await request_manager.fetch(signature, transaction_fetcher, sleep)
                        observation = parse_trade_observation(tx, signature, program_id,
                            whale_threshold_sol=float(os.getenv("HUNTER_WHALE_THRESHOLD_SOL", "5")))
                        if observation:
                            activity_store.add(observation)
                    except Exception:
                        LOGGER.warning("%s transaction parse failed", label, exc_info=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            LOGGER.warning("%s trade stream disconnected", label, exc_info=True)
            status_callback(label, "disconnected")
        if stop_event.is_set():
            break
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=backoff)
        except asyncio.TimeoutError:
            pass
        backoff = min(backoff * 2, 30)
    status_callback("pumpfun" if program_id == PUMP_PROGRAM_ID else "pumpswap", "disconnected")


async def run_whale_tracker(
    activity_store: WhaleActivityStore,
    stop_event: asyncio.Event,
    status_callback: Callable[[str, str], None],
    request_manager: RpcTransactionManager | None = None,
) -> None:
    request_manager = request_manager or RpcTransactionManager()
    await asyncio.gather(
        run_program_trade_stream(PUMP_PROGRAM_ID, activity_store, stop_event, status_callback,
                                 request_manager=request_manager),
        run_program_trade_stream(PUMPSWAP_PROGRAM_ID, activity_store, stop_event, status_callback,
                                 request_manager=request_manager),
    )
