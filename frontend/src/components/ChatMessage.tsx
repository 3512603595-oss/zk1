import { useState } from "react";
import { Check, Copy, RotateCcw } from "lucide-react";
import type { Message } from "../types";
import { MarkdownRenderer } from "./MarkdownRenderer";
import { ReasoningPanel } from "./ReasoningPanel";

interface ChatMessageProps {
  message: Message;
  isLastAssistant: boolean;
  streaming: boolean;
  onRegenerate: () => void;
}

export function ChatMessage({ message, isLastAssistant, streaming, onRegenerate }: ChatMessageProps) {
  const [copied, setCopied] = useState(false);

  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] whitespace-pre-wrap break-words rounded-2xl bg-[#eff6ff] px-4 py-2.5 text-[15px] leading-7 text-gray-900">
          {message.content}
        </div>
      </div>
    );
  }

  const hasReasoning = Boolean(message.reasoning_content) || Boolean(message.thinking_enabled);
  const isStreamingMsg = Boolean(message.streaming) || streaming;
  const hasContent = Boolean(message.content);
  const showError = message.status === "error";
  const showStopped = message.status === "stopped";

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // 忽略剪贴板错误
    }
  };

  return (
    <div className="w-full">
      {hasReasoning && (
        <ReasoningPanel
          content={message.reasoning_content ?? ""}
          streaming={isStreamingMsg}
          hasAnswer={hasContent}
          seconds={message.reasoningSeconds}
        />
      )}

      {showError ? (
        <div className="rounded-xl border border-red-100 bg-red-50/70 px-4 py-3 text-sm text-red-600">
          <div>{message.error ? `生成失败：${message.error}` : "生成失败，请重试"}</div>
          {isLastAssistant && !isStreamingMsg && (
            <button
              type="button"
              onClick={onRegenerate}
              className="mt-2 rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
            >
              重新生成
            </button>
          )}
        </div>
      ) : hasContent ? (
        <MarkdownRenderer content={message.content} annotations={message.annotations} />
      ) : isStreamingMsg ? (
        <div className="flex items-center gap-1 py-2">
          <span className="h-2 w-2 animate-pulse rounded-full bg-gray-300" />
          <span className="h-2 w-2 animate-pulse rounded-full bg-gray-300 [animation-delay:150ms]" />
          <span className="h-2 w-2 animate-pulse rounded-full bg-gray-300 [animation-delay:300ms]" />
        </div>
      ) : null}

      {message.finish_reason === "length" && (
        <p className="mt-2 text-xs text-amber-600">回答已达长度上限</p>
      )}
      {message.finish_reason === "content_filter" && (
        <p className="mt-2 text-xs text-amber-600">内容被安全策略拦截</p>
      )}
      {showStopped && <p className="mt-2 text-xs text-gray-400">已停止生成</p>}

      {!isStreamingMsg && !showError && (hasContent || showStopped) && (
        <div className="mt-2 flex items-center gap-3 text-xs text-gray-400">
          {hasContent && (
            <button
              type="button"
              onClick={handleCopy}
              className="flex items-center gap-1 transition hover:text-gray-600"
            >
              {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "已复制" : "复制"}
            </button>
          )}
          {isLastAssistant && (
            <button
              type="button"
              onClick={onRegenerate}
              className="flex items-center gap-1 transition hover:text-gray-600"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              重新生成
            </button>
          )}
        </div>
      )}
    </div>
  );
}
