import type { BalanceInfo } from "../types";
import { apiRequest } from "./client";

export function getBalance(): Promise<BalanceInfo> {
  return apiRequest<BalanceInfo>("/user/balance");
}

export function updateApiKey(apiKey: string): Promise<BalanceInfo> {
  return apiRequest<BalanceInfo>("/user/api-key", { method: "PUT", body: { api_key: apiKey } });
}
