import { useEffect, useState } from "react";
import { BrainCircuit, ChevronDown, ChevronRight } from "lucide-react";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface ReasoningPanelProps {
  content: string;
  streaming: boolean;
  hasAnswer: boolean;
  seconds?: number;
}

export function ReasoningPanel({ content, streaming, hasAnswer, seconds }: ReasoningPanelProps) {
  const [expanded, setExpanded] = useState(true);
  const [userToggled, setUserToggled] = useState(false);

  useEffect(() => {
    if (userToggled) return;
    if (streaming && !hasAnswer) setExpanded(true);
    else setExpanded(false);
  }, [streaming, hasAnswer, userToggled]);

  const thinking = streaming && !hasAnswer;
  const title = thinking
    ? "思考中…"
    : seconds != null
      ? `已深度思考（用时 ${Math.max(1, seconds)} 秒）`
      : "已深度思考";

  return (
    <div className="mb-2 rounded-xl border border-gray-100 bg-gray-50/60">
      <button
        type="button"
        onClick={() => {
          setUserToggled(true);
          setExpanded((v) => !v);
        }}
        className="flex w-full items-center gap-1.5 px-3 py-2 text-left text-xs text-gray-500 transition hover:text-gray-700"
      >
        <BrainCircuit className="h-3.5 w-3.5" />
        <span>{title}</span>
        {expanded ? (
          <ChevronDown className="ml-auto h-3.5 w-3.5" />
        ) : (
          <ChevronRight className="ml-auto h-3.5 w-3.5" />
        )}
      </button>
      {expanded && content && (
        <div className="max-h-80 overflow-y-auto border-l-2 border-gray-200 px-4 pb-3 pt-0.5 text-sm text-gray-500">
          <MarkdownRenderer content={content} />
        </div>
      )}
    </div>
  );
}
