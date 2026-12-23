import { expect, test } from "vitest";
import { formatBalanceText } from "../format";

test("formatBalanceText", () => {
  expect(formatBalanceText(null)).toBe("未设置 API Key");
  expect(
    formatBalanceText({ has_api_key: true, valid: false, masked_key: "sk-****abcd" }),
  ).toBe("获取失败");
  expect(
    formatBalanceText({
      has_api_key: true,
      valid: true,
      currency: "CNY",
      total_balance: "11.87",
      masked_key: "sk-****abcd",
    }),
  ).toBe("CNY 11.87");
});
