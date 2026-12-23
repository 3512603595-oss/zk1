"""DeepSeek 上游契约探测脚本（任务 8）。

用法（在 backend/ 下）：
    .venv/Scripts/python.exe scripts/probe_upstream.py

Key 来源：环境变量 DEEPSEEK_PROBE_API_KEY，或 backend/.env 中的
DEEPSEEK_PROBE_API_KEY / DEEPSEEK_API_KEY（不打印 Key）。
"""

import asyncio
import json
import os
import pathlib
import sys

import httpx

BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
TIMEOUT = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)
WEB_TOOL = [{"type": "deepseek_web_search"}]


def load_key() -> str:
    key = os.environ.get("DEEPSEEK_PROBE_API_KEY", "").strip()
    if key:
        return key
    env_file = pathlib.Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            if name.strip() in ("DEEPSEEK_PROBE_API_KEY", "DEEPSEEK_API_KEY") and value.strip():
                return value.strip()
    return ""


def brief(obj, limit: int = 1200) -> str:
    text = json.dumps(obj, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + "...(truncated)"


async def get_balance(client: httpx.AsyncClient, key: str) -> None:
    resp = await client.get(f"{BASE_URL}/user/balance", headers={"Authorization": f"Bearer {key}"})
    print(f"[1] balance status={resp.status_code}")
    print("    body:", brief(resp.json() if resp.status_code < 400 else resp.text))


async def stream_chat(client: httpx.AsyncClient, key: str, payload: dict):
    """返回 (status, chunks, error_text)。"""
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    chunks: list[dict] = []
    async with client.stream("POST", f"{BASE_URL}/chat/completions", json=payload, headers=headers) as resp:
        if resp.status_code >= 400:
            body = (await resp.aread()).decode("utf-8", errors="replace")
            return resp.status_code, chunks, body
        async for line in resp.aiter_lines():
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunks.append(json.loads(data))
            except ValueError:
                continue
    return 200, chunks, ""


def analyze(chunks: list[dict]) -> dict:
    content = ""
    reasoning = ""
    step_reasoning = ""
    has_step_events = False
    tool_events: list[dict] = []
    annotations = None
    server_tool_calls = None
    title = None
    finish_reason = None
    usage = None
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        if chunk.get("usage") is not None:
            usage = chunk.get("usage")
        choices = chunk.get("choices") or []
        if not choices:
            continue
        choice = choices[0] or {}
        delta = choice.get("delta") or {}
        rc = delta.get("reasoning_content")
        if rc:
            reasoning += rc
            step_reasoning += rc
        content += delta.get("content") or ""
        ste = choice.get("server_tool_event")
        if isinstance(ste, dict):
            if ste.get("type") == "step_reasoning_done":
                has_step_events = True
                step_reasoning = ""
            tool_events.append(ste)
        if delta.get("annotations") is not None:
            annotations = delta.get("annotations")
        if delta.get("server_tool_calls") is not None:
            server_tool_calls = delta.get("server_tool_calls")
        if delta.get("title") is not None:
            title = delta.get("title")
        if choice.get("finish_reason") is not None:
            finish_reason = choice.get("finish_reason")
    return {
        "chunks": len(chunks),
        "content": content,
        "reasoning": reasoning,
        "final_reasoning": step_reasoning if has_step_events else reasoning,
        "has_step_events": has_step_events,
        "tool_events": tool_events,
        "annotations": annotations,
        "server_tool_calls": server_tool_calls,
        "title": title,
        "finish_reason": finish_reason,
        "usage": usage,
    }


async def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    key = load_key()
    if not key:
        print("未找到 DEEPSEEK_PROBE_API_KEY：请在 backend/.env 或环境变量中设置后重试。")
        return

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        # 1. 余额
        await get_balance(client, key)

        # 2. flash + 思考 + title
        payload2 = {
            "model": "deepseek-flash",
            "messages": [{"role": "user", "content": "用一句话介绍昆明。"}],
            "stream": True,
            "thinking": {"type": "enabled"},
            "title": {"enabled": True},
        }
        status, chunks, err = await stream_chat(client, key, payload2)
        if status != 200:
            print(f"[2] flash+thinking status={status} err={err[:500]}")
            return
        a2 = analyze(chunks)
        print(
            f"[2] flash+thinking: chunks={a2['chunks']} reasoning_len={len(a2['reasoning'])} "
            f"content={a2['content'][:80]!r} title={a2['title']!r} finish={a2['finish_reason']} "
            f"has_step_events={a2['has_step_events']}"
        )

        # 3. flash + 思考 + 联网（深度思考搜索）
        payload3 = {
            "model": "deepseek-flash",
            "messages": [{"role": "user", "content": "今天昆明天气怎么样？"}],
            "stream": True,
            "thinking": {"type": "enabled"},
            "tools": WEB_TOOL,
            "title": {"enabled": True},
        }
        status, chunks, err = await stream_chat(client, key, payload3)
        if status != 200:
            print(f"[3] flash+thinking+web_search status={status} err={err[:800]}")
            a3 = None
        else:
            a3 = analyze(chunks)
            ev_summary = []
            for ev in a3["tool_events"]:
                call = ev.get("call") or {}
                ev_summary.append(
                    {
                        "type": ev.get("type"),
                        "step": ev.get("step"),
                        "call_id": call.get("id"),
                        "kind": call.get("kind"),
                        "action": call.get("action"),
                        "status": call.get("status"),
                        "sources_n": len(call.get("sources") or []),
                    }
                )
            print(
                f"[3] flash+thinking+web_search: chunks={a3['chunks']} reasoning_len={len(a3['reasoning'])} "
                f"final_reasoning_len={len(a3['final_reasoning'])} content={a3['content'][:80]!r} "
                f"title={a3['title']!r} finish={a3['finish_reason']} has_step_events={a3['has_step_events']}"
            )
            print("    tool_events:", brief(ev_summary, 1500))
            print(
                "    server_tool_calls[0] keys:",
                list((a3["server_tool_calls"] or [{}])[0].keys())
                if a3["server_tool_calls"]
                else None,
                "| steps:",
                len(a3["server_tool_calls"] or []),
            )
            print(
                "    server_tool_calls steps reasoning_len:",
                [len(s.get("reasoning_content") or "") for s in (a3["server_tool_calls"] or [])],
            )
            print("    annotations:", brief(a3["annotations"], 600))

        # 4. v4-pro + 联网
        payload4 = {
            "model": "deepseek-v4-pro",
            "messages": [{"role": "user", "content": "今天昆明天气怎么样？"}],
            "stream": True,
            "thinking": {"type": "disabled"},
            "tools": WEB_TOOL,
        }
        status, chunks, err = await stream_chat(client, key, payload4)
        if status == 200:
            a4 = analyze(chunks)
            print(
                f"[4] v4-pro+web_search: status=200 chunks={a4['chunks']} content={a4['content'][:60]!r} "
                f"tool_events={len(a4['tool_events'])} finish={a4['finish_reason']}"
            )
        else:
            print(f"[4] v4-pro+web_search: status={status} err={brief(err, 600)}")

        # 4b. v4-pro + title
        payload4b = {
            "model": "deepseek-v4-pro",
            "messages": [{"role": "user", "content": "你好"}],
            "stream": True,
            "thinking": {"type": "disabled"},
            "title": {"enabled": True},
        }
        status, chunks, err = await stream_chat(client, key, payload4b)
        if status == 200:
            a4b = analyze(chunks)
            print(f"[4b] v4-pro+title: status=200 title={a4b['title']!r} content={a4b['content'][:40]!r}")
        else:
            print(f"[4b] v4-pro+title: status={status} err={brief(err, 400)}")

        # 5. 带 tools 的多轮：回传 reasoning_content + server_tool_calls
        if a3 is not None:
            assistant_hist = {
                "role": "assistant",
                "content": a3["content"],
                "reasoning_content": a3["final_reasoning"],
                "server_tool_calls": a3["server_tool_calls"],
            }
            payload5 = {
                "model": "deepseek-flash",
                "messages": [
                    {"role": "user", "content": "今天昆明天气怎么样？"},
                    assistant_hist,
                    {"role": "user", "content": "那明天呢？"},
                ],
                "stream": True,
                "thinking": {"type": "enabled"},
                "tools": WEB_TOOL,
            }
            status, chunks, err = await stream_chat(client, key, payload5)
            if status == 200:
                a5 = analyze(chunks)
                print(
                    f"[5] multi-turn with tools (reasoning_content+server_tool_calls): status=200 "
                    f"chunks={a5['chunks']} content={a5['content'][:60]!r} tool_events={len(a5['tool_events'])}"
                )
            else:
                print(f"[5] multi-turn with tools: status={status} err={brief(err, 600)}")

        # 5b. 带 tools 的多轮：历史 assistant 的 reasoning_content 为空字符串
        payload5b = {
            "model": "deepseek-flash",
            "messages": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好呀", "reasoning_content": ""},
                {"role": "user", "content": "今天昆明天气怎么样？"},
            ],
            "stream": True,
            "thinking": {"type": "disabled"},
            "tools": WEB_TOOL,
        }
        status, chunks, err = await stream_chat(client, key, payload5b)
        if status == 200:
            a5b = analyze(chunks)
            print(
                f"[5b] tools + empty reasoning_content: status=200 chunks={a5b['chunks']} "
                f"content={a5b['content'][:60]!r} tool_events={len(a5b['tool_events'])}"
            )
        else:
            print(f"[5b] tools + empty reasoning_content: status={status} err={brief(err, 600)}")


if __name__ == "__main__":
    asyncio.run(main())
