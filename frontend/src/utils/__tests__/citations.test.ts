import { expect, test } from "vitest";
import { insertCitationMarkers } from "../citations";

const anno = (url: string, start: number, end: number) => ({
  type: "url_citation" as const,
  url_citation: { url, title: url, start_index: start, end_index: end },
});

test("inserts superscript-style markdown links at code point positions", () => {
  expect(insertCitationMarkers("你好世界", [anno("https://a.com", 0, 2)])).toBe(
    "你好[1](https://a.com)世界",
  );
});

test("handles emoji code points and multiple annotations in any order", () => {
  expect(
    insertCitationMarkers("😀hi", [anno("https://b.com", 1, 3), anno("https://a.com", 0, 1)]),
  ).toBe("😀[1](https://a.com)hi[2](https://b.com)");
});

test("ignores out-of-range annotations", () => {
  expect(insertCitationMarkers("abc", [anno("https://a.com", 0, 99)])).toBe("abc");
});
