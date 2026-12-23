import type { LoginByKeyResponse, TokenResponse, User } from "../types";
import { apiRequest } from "./client";

export function register(username: string, password: string): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/auth/register", {
    method: "POST",
    body: { username, password },
    auth: false,
  });
}

export function login(username: string, password: string): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/auth/login", {
    method: "POST",
    body: { username, password },
    auth: false,
  });
}

export function loginByKey(apiKey: string): Promise<LoginByKeyResponse> {
  return apiRequest<LoginByKeyResponse>("/auth/login-by-key", {
    method: "POST",
    body: { api_key: apiKey },
    auth: false,
  });
}

export function fetchMe(): Promise<User> {
  return apiRequest<User>("/auth/me");
}
