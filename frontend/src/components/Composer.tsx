import { useEffect, useRef, type ReactNode } from "react";
import { ArrowUp, Globe, Sparkles, Square } from "lucide-react";

interface ComposerProps {
  value: string;
  onChange(v: string): void;
  onSend(): void;
  onStop(): void;
  streaming: boolean;
  thinking: boolean;
  onThinkingChange(v: boolean): void;
  webSearch: boolean;
  onWebSearchChange(v: boolean): void;
  webSearchDisabled?: boolean;
  disabled?: boolean;
  centerSlot?: ReactNode;
  hint?: string | null;
}

export function Composer({
  value,
  onChange,
  onSend,
  onStop,
  streaming,
  thinking,
  onThinkingChange,
  webSearch,
  onWebSearchChange,
  webSearchDisabled = false,
  disabled = false,
  centerSlot,
  hint,
}: ComposerProps) {
  const taRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = taRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [value]);

  return (
    <div className="mx-auto w-full max-w-[820px] px-4 pb-4">
      <div className="rounded-3xl border border-gray-200 bg-white px-4 pb-2.5 pt-3 shadow-[0_2px_12px_rgba(0,0,0,0.04)] transition focus-within:border-gray-300">
        <textarea
          ref={taRef}
          rows={1}
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              onSend();
            }
          }}
          placeholder="给 DeepSeek 发送消息"
          className="block max-h-40 w-full resize-none bg-transparent text-[15px] leading-7 text-gray-800 outline-none placeholder:text-gray-400 disabled:opacity-60"
        />
        <div className="mt-2 flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => onThinkingChange(!thinking)}
              className={`flex items-center gap-1 rounded-full border px-3 py-1.5 text-xs transition ${
                thinking
                  ? "border-blue-200 bg-blue-50 text-blue-600"
                  : "border-gray-200 text-gray-500 hover:bg-gray-50"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              深度思考
            </button>
            <button
              type="button"
              disabled={webSearchDisabled}
              title={webSearchDisabled ? "联网搜索仅支持 DeepSeek-V4.1-Flash 模型" : undefined}
              onClick={() => onWebSearchChange(!webSearch)}
              className={`flex items-center gap-1 rounded-full border px-3 py-1.5 text-xs transition ${
                webSearchDisabled
                  ? "cursor-not-allowed border-gray-200 text-gray-300"
                  : webSearch
                    ? "border-blue-200 bg-blue-50 text-blue-600"
                    : "border-gray-200 text-gray-500 hover:bg-gray-50"
              }`}
            >
              <Globe className="h-3.5 w-3.5" />
              联网搜索
            </button>
          </div>
          <div className="flex items-center gap-2">
            {centerSlot}
            <button
              type="button"
              onClick={streaming ? onStop : onSend}
              disabled={disabled || (!streaming && !value.trim())}
              aria-label={streaming ? "停止生成" : "发送"}
              className={`flex h-9 w-9 items-center justify-center rounded-full text-white transition ${
                streaming ? "bg-gray-800 hover:bg-gray-700" : "bg-[#4d6bfe] hover:bg-[#3f5be8]"
              } disabled:cursor-not-allowed disabled:opacity-40`}
            >
              {streaming ? (
                <Square className="h-3.5 w-3.5 fill-current" />
              ) : (
                <ArrowUp className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>
        {hint && <p className="mt-1.5 px-1 text-[11px] text-gray-400">{hint}</p>}
      </div>
      <p className="mt-2 text-center text-[11px] text-gray-400">内容由 AI 生成，请仔细甄别</p>
    </div>
  );
}
