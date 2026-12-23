import type { ChatStreamRequest, Citation, SearchEvent } from "../types";
import { createSSEParser, type SSEEvent } from "../utils/sse";
import { getToken, parseErrorResponse } from "./client";

export interface ChatStreamMeta {
  conversation_id: number;
  user_message_id: number | null;
  regenerate: boolean;
}

export interface ChatStreamDone {
  assistant_message_id: number | null;
  conversation_id: number;
  title: string | null;
  finish_reason: string | null;
  annotations: Citation[] | null;
  usage: unknown;
}

export interface ChatStreamError {
  code: string;
  message: string;
  assistant_message_id?: number | null;
}

export interface ChatStreamHandlers {
  onMeta?: (d: ChatStreamMeta) => void;
  onReasoning?: (d: { delta: string }) => void;
  onContent?: (d: { delta: string }) => void;
  onSearch?: (d: SearchEvent) => void;
  onDone?: (d: ChatStreamDone) => void;
  onError?: (d: ChatStreamError) => void;
}

export async function streamChat(
  body: ChatStreamRequest,
  handlers: ChatStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch("/api/chat/stream", {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      signal,
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new Error("网络异常，请检查网络后重试");
  }

  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw parseErrorResponse(res.status, data);
  }
  if (!res.body) {
    throw new Error("当前浏览器不支持流式响应");
  }

  const dispatch = (ev: SSEEvent) => {
    switch (ev.event) {
      case "meta":
        handlers.onMeta?.(ev.data);
        break;
      case "reasoning":
        handlers.onReasoning?.(ev.data);
        break;
      case "content":
        handlers.onContent?.(ev.data);
        break;
      case "search":
        handlers.onSearch?.(ev.data);
        break;
      case "done":
        handlers.onDone?.(ev.data);
        break;
      case "error":
        handlers.onError?.(ev.data);
        break;
    }
  };

  const parser = createSSEParser(dispatch);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      parser.push(decoder.decode(value, { stream: true }));
    }
    parser.push(decoder.decode());
    parser.flush();
  } finally {
    reader.releaseLock();
  }
}
