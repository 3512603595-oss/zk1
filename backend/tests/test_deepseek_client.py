import asyncio
import json

import httpx
import pytest

from app.services.deepseek import (
    DeepSeekClient,
    UpstreamHTTPError,
    UpstreamStreamError,
    map_upstream_error,
)


def test_get_balance_ok():
    def handler(req):
        assert req.headers["Authorization"] == "Bearer sk-test"
        assert req.url.path == "/user/balance"
        return httpx.Response(200, json={"is_available": True, "balance_infos": []})

    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(handler))
    assert asyncio.run(ds.get_balance("sk-test"))["is_available"] is True


def test_get_balance_401_raises():
    ds = DeepSeekClient(
        "https://api.deepseek.com",
        transport=httpx.MockTransport(lambda req: httpx.Response(401, json={"error": {"message": "bad"}})),
    )
    with pytest.raises(UpstreamHTTPError) as ei:
        asyncio.run(ds.get_balance("sk-bad"))
    assert ei.value.status_code == 401


def test_stream_chat_parses_sse_until_done():
    body = b'data: {"choices":[{"delta":{"content":"hi"}}]}\n\ndata: [DONE]\n\n'

    def handler(req):
        assert req.url.path == "/chat/completions"
        assert json.loads(req.content) == {"model": "deepseek-flash", "stream": True}
        return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})

    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(handler))

    async def collect():
        return [c async for c in ds.stream_chat("sk-test", {"model": "deepseek-flash", "stream": True})]

    chunks = asyncio.run(collect())
    assert chunks == [{"choices": [{"delta": {"content": "hi"}}]}]


def test_stream_chat_401_raises_http_error():
    ds = DeepSeekClient(
        "https://api.deepseek.com",
        transport=httpx.MockTransport(lambda req: httpx.Response(401, text="no")),
    )

    async def collect():
        return [c async for c in ds.stream_chat("sk-bad", {})]

    with pytest.raises(UpstreamHTTPError):
        asyncio.run(collect())


def test_stream_chat_error_chunk_raises_stream_error():
    body = b'data: {"error":{"message":"boom"}}\n\n'
    ds = DeepSeekClient(
        "https://api.deepseek.com",
        transport=httpx.MockTransport(lambda req: httpx.Response(200, content=body)),
    )

    async def collect():
        return [c async for c in ds.stream_chat("sk-test", {})]

    with pytest.raises(UpstreamStreamError) as ei:
        asyncio.run(collect())
    assert "boom" in str(ei.value)


def test_map_upstream_error():
    assert map_upstream_error(401, "")[0] == "API_KEY_INVALID"
    assert map_upstream_error(402, "")[0] == "INSUFFICIENT_BALANCE"
    assert map_upstream_error(429, "")[0] == "RATE_LIMITED"
    code, msg = map_upstream_error(400, '{"error":{"message":"bad model"}}')
    assert code == "UPSTREAM_BAD_REQUEST"
    assert "bad model" in msg
    assert map_upstream_error(500, "")[0] == "UPSTREAM_ERROR"
