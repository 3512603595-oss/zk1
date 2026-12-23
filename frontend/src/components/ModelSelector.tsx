import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";
import type { ModelId } from "../types";

export interface ModelInfo {
  id: ModelId;
  name: string;
  description: string;
}

export const MODELS: ModelInfo[] = [
  { id: "deepseek-flash", name: "DeepSeek-V4.1-Flash", description: "响应更快，适合日常对话" },
  { id: "deepseek-v4-pro", name: "DeepSeek-V4-Pro", description: "能力更强，适合复杂任务" },
];

export function modelName(id: ModelId | string): string {
  return MODELS.find((m) => m.id === id)?.name ?? "DeepSeek-V4.1-Flash";
}

interface ModelSelectorProps {
  value: ModelId;
  onChange(id: ModelId): void;
  disabled?: boolean;
}

export function ModelSelector({ value, onChange, disabled = false }: ModelSelectorProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const current = MODELS.find((m) => m.id === value) ?? MODELS[0];

  useEffect(() => {
    if (!open) return;
    const onDocMouseDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDocMouseDown);
    return () => document.removeEventListener("mousedown", onDocMouseDown);
  }, [open]);

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1 rounded-full border border-gray-200 px-3 py-1.5 text-xs text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {current.name}
        <ChevronDown className={`h-3.5 w-3.5 transition ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="absolute bottom-full right-0 z-20 mb-2 w-64 rounded-xl border border-gray-100 bg-white p-1.5 shadow-lg">
          {MODELS.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => {
                onChange(m.id);
                setOpen(false);
              }}
              className="flex w-full items-start gap-2 rounded-lg px-2.5 py-2 text-left transition hover:bg-gray-50"
            >
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium text-gray-800">{m.name}</div>
                <div className="text-[11px] text-gray-400">{m.description}</div>
              </div>
              {m.id === value && <Check className="mt-0.5 h-4 w-4 shrink-0 text-[#4d6bfe]" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
