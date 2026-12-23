import { useMemo, useState } from "react";
import { CheckCircle2, Globe, Loader2, XCircle } from "lucide-react";
import type { SearchEvent, ToolCall } from "../types";
import { collectSources, describeCall, hostOf } from "../utils/searchEvents";

interface CallItem {
  key: string;
  step: number;
  started?: ToolCall;
  completed?: ToolCall;
}

function buildCallItems(events: SearchEvent[]): CallItem[] {
  const items: CallItem[] = [];
  const map = new Map<string, CallItem>();
  for (const ev of events) {
    const call = ev.call;
    if (!call) continue;
    const key = call.id ?? `${ev.step}-${call.index}`;
    if (ev.type === "call_started") {
      const item: CallItem = { key, step: ev.step, started: call };
      items.push(item);
      map.set(key, item);
    } else if (ev.type === "call_completed") {
      const existing = map.get(key);
      if (existing) {
        existing.completed = call;
      } else {
        const item: CallItem = { key, step: ev.step, completed: call };
        items.push(item);
        map.set(key, item);
      }
    }
  }
  return items;
}

export function SearchPanel({ events }: { events: SearchEvent[] }) {
  const items = useMemo(() => buildCallItems(events), [events]);
  const sources = useMemo(() => collectSources(events), [events]);
  const [showAll, setShowAll] = useState(false);

  if (items.length === 0 && sources.length === 0) return null;
  const visibleSources = showAll ? sources : sources.slice(0, 8);

  return (
    <div className="mb-2 rounded-xl border border-gray-100 bg-gray-50/60 px-3 py-2 text-xs text-gray-600">
      <div className="flex items-center gap-1.5 font-medium text-gray-600">
        <Globe className="h-3.5 w-3.5" />
        联网搜索
      </div>

      {items.length > 0 && (
        <div className="mt-1.5 space-y-1">
          {items.map((item) => {
            const call = item.started ?? item.completed;
            if (!call) return null;
            const done = item.completed;
            const failed = done?.status === "failed" || Boolean(done?.error);
            return (
              <div key={item.key} className="flex items-start gap-1.5 leading-5 text-gray-500">
                {done ? (
                  failed ? (
                    <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-400" />
                  ) : (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-green-500" />
                  )
                ) : (
                  <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-[#4d6bfe]" />
                )}
                <div className="min-w-0 flex-1 break-all">
                  <span>{describeCall(call)}</span>
                  {done && !failed && Array.isArray(done.sources) && done.sources.length > 0 && (
                    <span className="ml-1 text-gray-400">· {done.sources.length} 个来源</span>
                  )}
                  {failed && <span className="ml-1 text-red-400">· 失败</span>}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {sources.length > 0 && (
        <div className="mt-2 border-t border-gray-100 pt-2">
          <div className="grid gap-1.5 sm:grid-cols-2">
            {visibleSources.map((s) => (
              <a
                key={s.url}
                href={s.url}
                target="_blank"
                rel="noreferrer"
                className="block rounded-lg border border-gray-100 bg-white px-2.5 py-1.5 transition hover:border-gray-200 hover:bg-gray-50"
              >
                <div className="truncate font-medium text-gray-700">{s.title || s.url}</div>
                <div className="truncate text-[11px] text-gray-400">
                  {s.site_name || hostOf(s.url)}
                </div>
              </a>
            ))}
          </div>
          {sources.length > 8 && (
            <button
              type="button"
              onClick={() => setShowAll((v) => !v)}
              className="mt-1.5 text-[11px] text-[#4d6bfe] hover:underline"
            >
              {showAll ? "收起" : `展开全部 ${sources.length} 个来源`}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
