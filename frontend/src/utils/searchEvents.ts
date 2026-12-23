import type { Message, SearchEvent, ServerToolStep, Source, ToolCall } from "../types";

export function searchEventsFromServerToolCalls(
  toolCalls: ServerToolStep[] | null | undefined,
): SearchEvent[] {
  const events: SearchEvent[] = [];
  for (const step of toolCalls ?? []) {
    for (const call of step.calls ?? []) {
      events.push({ type: "call_started", step: step.index, call });
      events.push({ type: "call_completed", step: step.index, call });
    }
  }
  return events;
}

export function collectSources(events: SearchEvent[]): Source[] {
  const seen = new Set<string>();
  const out: Source[] = [];
  for (const ev of events) {
    if (ev.type !== "call_completed" || !ev.call) continue;
    for (const s of ev.call.sources ?? []) {
      if (s && s.url && !seen.has(s.url)) {
        seen.add(s.url);
        out.push(s);
      }
    }
    const page = ev.call.page;
    if (page && page.url && !seen.has(page.url)) {
      seen.add(page.url);
      out.push({ url: page.url, title: page.title ?? null });
    }
  }
  return out;
}

export function getSourcesForMessage(message: Message): Source[] {
  let events: SearchEvent[] = [];
  if (message.searchEvents && message.searchEvents.length > 0) {
    events = message.searchEvents;
  } else if (message.server_tool_calls && message.server_tool_calls.length > 0) {
    events = searchEventsFromServerToolCalls(message.server_tool_calls);
  }
  return collectSources(events);
}

export function describeCall(call: ToolCall): string {
  const action = call.action ?? {};
  switch (action.type) {
    case "search":
      return `搜索：${(action.queries ?? []).join("、") || "—"}`;
    case "open_page":
      return `打开网页：${action.url ?? ""}`;
    case "find_in_page":
      return `页内查找：${action.pattern ?? ""}`;
    case "read_link":
      return `阅读链接：${action.url ?? ""}`;
    default:
      return call.kind === "deep_search" ? "深度思考搜索" : "联网搜索";
  }
}

export function hostOf(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}
