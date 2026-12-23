import { expect, test } from "vitest";
import { createSSEParser } from "../sse";

test("parses events split across chunks and multiple events per chunk", () => {
  const out: Array<{ event: string; data: unknown }> = [];
  const p = createSSEParser((e) => out.push(e));
  p.push('event: content\ndata: {"del');
  p.push('ta":"你"}\n\nevent: content\ndata: {"delta":"好"}\n\n');
  expect(out).toEqual([
    { event: "content", data: { delta: "你" } },
    { event: "content", data: { delta: "好" } },
  ]);
});

test("handles CRLF, multi-line data, and ignores malformed JSON", () => {
  const out: Array<{ event: string; data: unknown }> = [];
  const p = createSSEParser((e) => out.push(e));
  p.push('event: done\r\ndata: {"a":\r\ndata: 1}\r\n\r\nevent: content\ndata: {bad}\n\n');
  expect(out).toEqual([{ event: "done", data: { a: 1 } }]);
});

test("flush handles trailing event without blank line", () => {
  const out: Array<{ event: string; data: unknown }> = [];
  const p = createSSEParser((e) => out.push(e));
  p.push('event: error\ndata: {"message":"x"}');
  p.flush();
  expect(out).toEqual([{ event: "error", data: { message: "x" } }]);
});
