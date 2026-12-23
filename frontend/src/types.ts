export interface User {
  id: number;
  username: string;
  has_api_key: boolean;
  api_key_masked: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface LoginByKeyResponse extends TokenResponse {
  created: boolean;
}

export type ModelId = "deepseek-flash" | "deepseek-v4-pro";

export interface Conversation {
  id: number;
  title: string;
  model: ModelId;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  type: "url_citation";
  url_citation: {
    url: string;
    title?: string;
    start_index: number;
    end_index: number;
  };
}

export interface Source {
  url: string;
  title?: string | null;
  snippet?: string;
  site_name?: string | null;
  published_at?: string | null;
}

export interface ToolCall {
  index: number;
  id?: string;
  type?: string;
  kind?: string;
  action?: {
    type?: string;
    queries?: string[];
    url?: string;
    pattern?: string;
  };
  status?: string;
  sources?: Source[];
  page?: { url?: string; title?: string | null; published_at?: string | null };
  error?: { code?: string };
  reasoning_content?: string;
  calls?: ToolCall[];
}

export interface ServerToolStep {
  index: number;
  reasoning_content?: string;
  calls: ToolCall[];
}

export interface SearchEvent {
  type: "step_reasoning_done" | "call_started" | "call_completed";
  step: number;
  call?: ToolCall;
}

export interface Message {
  id: number | null;
  role: "user" | "assistant";
  content: string;
  reasoning_content?: string | null;
  final_reasoning?: string | null;
  server_tool_calls?: ServerToolStep[] | null;
  annotations?: Citation[] | null;
  model?: string | null;
  thinking_enabled?: boolean;
  web_search_enabled?: boolean;
  status?: string;
  finish_reason?: string | null;
  created_at?: string;
  // 前端流式期间附带的字段
  streaming?: boolean;
  error?: string;
  searchEvents?: SearchEvent[];
  reasoningStartedAt?: number;
  reasoningSeconds?: number;
}

export interface BalanceInfo {
  has_api_key: boolean;
  valid: boolean;
  is_available?: boolean;
  currency?: string | null;
  total_balance?: string | null;
  granted_balance?: string | null;
  topped_up_balance?: string | null;
  masked_key?: string | null;
  error?: string | null;
}

export interface ChatStreamRequest {
  conversation_id: number;
  content?: string;
  model?: ModelId;
  thinking?: boolean;
  web_search?: boolean;
  regenerate?: boolean;
}
