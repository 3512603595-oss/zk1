import type { BalanceInfo } from "../types";
import { apiRequest } from "./client";

export function getBalance(): Promise<BalanceInfo> {
  return apiRequest<BalanceInfo>("/user/balance");
}
