import json
from typing import Any, AsyncIterator

import httpx

DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=600.0, write=30.0, pool=10.0)


class UpstreamHTTPError(Exception):
    def __init__(self, status_code: int, body_text: str = ""):
        super().__init__(f"upstream http {status_code}")
        self.status_code = status_code
        self.body_text = body_text


class UpstreamStreamError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _extract_error_message(body_text: str) -> str:
    try:
        data = json.loads(body_text)
    except (ValueError, TypeError):
        return body_text or ""
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, dict) and err.get("message"):
        return str(err["message"])
    if isinstance(err, str):
        return err
    if isinstance(data, dict) and data.get("message"):
        return str(data["message"])
    return body_text or ""


def map_upstream_error(status_code: int, body_text: str) -> tuple[str, str]:
    if status_code in (401, 403):
        return ("API_KEY_INVALID", "API Key 无效，请在左下角「更换 API Key」中更新")
    if status_code == 402:
        return ("INSUFFICIENT_BALANCE", "DeepSeek 账户余额不足，请充值后重试")
    if status_code == 429:
        return ("RATE_LIMITED", "请求过于频繁，请稍后再试")
    if status_code == 400:
        message = _extract_error_message(body_text).strip() or "请求参数不被 DeepSeek API 接受"
        return ("UPSTREAM_BAD_REQUEST", message[:300])
    return ("UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")


class DeepSeekClient:
    def __init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            transport=self.transport,
            timeout=DEFAULT_TIMEOUT,
        )

    async def get_balance(self, api_key: str) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {api_key}"}
        async with self._client() as client:
            resp = await client.get("/user/balance", headers=headers)
            if resp.status_code >= 400:
                raise UpstreamHTTPError(resp.status_code, resp.text)
            return resp.json()

    async def stream_chat(
        self, api_key: str, payload: dict[str, Any]
    ) -> AsyncIterator[dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }
        async with self._client() as client:
            async with client.stream(
                "POST", "/chat/completions", json=payload, headers=headers
            ) as resp:
                if resp.status_code >= 400:
                    body = await resp.aread()
                    raise UpstreamHTTPError(
                        resp.status_code, body.decode("utf-8", errors="replace")
                    )
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data:
                        continue
                    if data == "[DONE]":
                        break
                    try:
                        obj = json.loads(data)
                    except ValueError:
                        continue
                    if isinstance(obj, dict) and obj.get("error"):
                        raise UpstreamStreamError(
                            _extract_error_message(json.dumps(obj, ensure_ascii=False))
                        )
                    yield obj
