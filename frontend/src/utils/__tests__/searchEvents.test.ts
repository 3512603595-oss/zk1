import { expect, test } from "vitest";
import { collectSources, searchEventsFromServerToolCalls } from "../searchEvents";

const toolCalls = [
  {
    index: 0,
    reasoning_content: "",
    calls: [
      {
        index: 0,
        id: "c1",
        type: "deepseek_web_search",
        kind: "search",
        action: { type: "search", queries: ["昆明天气"] },
        status: "completed",
        sources: [
          { url: "https://a.com", title: "A", site_name: "A站" },
          { url: "https://b.com", title: "B" },
        ],
      },
      {
        index: 1,
        id: "c2",
        type: "deepseek_web_search",
        kind: "search",
        action: { type: "search", queries: ["昆明 明天"] },
        status: "completed",
        sources: [{ url: "https://a.com", title: "A" }],
      },
    ],
  },
];

test("searchEventsFromServerToolCalls flattens steps into started/completed events", () => {
  const evs = searchEventsFromServerToolCalls(toolCalls);
  expect(evs.map((e) => `${e.type}:${e.call!.id}`)).toEqual([
    "call_started:c1",
    "call_completed:c1",
    "call_started:c2",
    "call_completed:c2",
  ]);
});

test("collectSources dedupes by url and includes page", () => {
  const evs = searchEventsFromServerToolCalls(toolCalls);
  expect(collectSources(evs).map((s) => s.url)).toEqual(["https://a.com", "https://b.com"]);
});

test("collectSources includes page from completed read_link calls", () => {
  const evs = searchEventsFromServerToolCalls([
    {
      index: 0,
      calls: [
        {
          index: 0,
          id: "p1",
          kind: "read_link",
          status: "completed",
          page: { url: "https://page.com", title: "P" },
        },
      ],
    },
  ]);
  expect(collectSources(evs).map((s) => s.url)).toEqual(["https://page.com"]);
});
