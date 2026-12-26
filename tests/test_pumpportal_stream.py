import asyncio
import json
from datetime import datetime, timezone

from nick_ai.hunter.pumpportal_stream import run_new_token_stream
from nick_ai.hunter.store import MarketEventStore


class FakeSocket:
    def __init__(self, stop_event):
        self.stop_event = stop_event
        self.sent = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def send(self, message):
        self.sent.append(json.loads(message))

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not hasattr(self, "yielded"):
            self.yielded = True
            return json.dumps({
                "mint": "mint-readonly",
                "name": "Read Only",
                "symbol": "RO",
                "signature": "sig-readonly",
            })
        self.stop_event.set()
        raise StopAsyncIteration


def test_stream_subscribes_and_stores_new_token_without_trading():
    async def scenario():
        stop_event = asyncio.Event()
        socket = FakeSocket(stop_event)
        store = MarketEventStore()
        statuses = []

        def connect(url, **kwargs):
            assert url == "wss://pumpportal.fun/api/data"
            assert kwargs["ping_interval"] == 20
            return socket

        await run_new_token_stream(
            store,
            stop_event,
            lambda state, timestamp: statuses.append((state, timestamp)),
            connect=connect,
        )

        events = store.latest()
        assert len(events) == 1
        assert events[0].token_address == "mint-readonly"
        assert events[0].event_type == "token_created"
        assert events[0].source == "pumpportal_unofficial"
        assert socket.sent == [{"method": "subscribeNewToken"}]
        assert statuses[0][0] == "connecting"
        assert ("connected", None) in statuses
        assert statuses[-1][0] == "disconnected"

    asyncio.run(scenario())
