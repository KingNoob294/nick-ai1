import asyncio
from urllib.error import HTTPError
from email.message import Message

from nick_ai.hunter.whale_tracker import RpcTransactionManager


def test_rpc_manager_deduplicates_concurrent_and_cached_signatures():
    async def scenario():
        manager = RpcTransactionManager(cache_ttl_seconds=60)
        calls = []
        def fetcher(signature):
            calls.append(signature)
            return {"result": {"signature": signature}}
        first, second = await asyncio.gather(
            manager.fetch("same-signature", fetcher),
            manager.fetch("same-signature", fetcher),
        )
        third = await manager.fetch("same-signature", fetcher)
        assert first == second == third
        assert calls == ["same-signature"]
    asyncio.run(scenario())


def test_rpc_manager_retries_http_429_with_backoff():
    async def scenario():
        manager = RpcTransactionManager(max_retries=2)
        calls = []
        delays = []
        def fetcher(signature):
            calls.append(signature)
            if len(calls) == 1:
                headers = Message()
                headers["Retry-After"] = "2"
                raise HTTPError("https://rpc.invalid", 429, "rate limited", headers, None)
            return {"result": {"ok": True}}
        async def fake_sleep(delay):
            delays.append(delay)
        result = await manager.fetch("retry-signature", fetcher, fake_sleep)
        assert result == {"result": {"ok": True}}
        assert len(calls) == 2
        assert delays == [2.0]
    asyncio.run(scenario())


def test_rpc_manager_does_not_retry_non_rate_limit_client_errors():
    async def scenario():
        manager = RpcTransactionManager(max_retries=3)
        calls = []
        def fetcher(signature):
            calls.append(signature)
            headers = Message()
            raise HTTPError("https://rpc.invalid", 400, "bad request", headers, None)
        try:
            await manager.fetch("bad-signature", fetcher, lambda _: asyncio.sleep(0))
        except HTTPError as exc:
            assert exc.code == 400
        else:
            raise AssertionError("HTTP 400 should propagate")
        assert len(calls) == 1
    asyncio.run(scenario())
