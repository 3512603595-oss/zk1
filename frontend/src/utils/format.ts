import type { BalanceInfo } from "../types";

export function formatBalanceText(balance: BalanceInfo | null): string {
  if (!balance || !balance.has_api_key) return "未设置 API Key";
  if (!balance.valid) return "获取失败";
  return `${balance.currency ?? "CNY"} ${balance.total_balance ?? "0.00"}`;
}
