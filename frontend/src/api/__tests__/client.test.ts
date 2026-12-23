import { expect, test } from "vitest";
import { parseErrorResponse } from "../client";

test("parseErrorResponse prefers detail.code/detail.message", () => {
  const e1 = parseErrorResponse(400, { detail: { code: "X", message: "出错了" } });
  expect(e1).toMatchObject({ status: 400, code: "X", message: "出错了" });
  const e2 = parseErrorResponse(422, { detail: [{ msg: "bad" }] });
  expect(e2.code).toBe("VALIDATION_ERROR");
  expect(e2.message).toBeTruthy();
});
