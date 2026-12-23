import type { Conversation, Message } from "../types";
import { apiRequest } from "./client";

export function listConversations(): Promise<{ conversations: Conversation[] }> {
  return apiRequest<{ conversations: Conversation[] }>("/conversations");
}

export function createConversation(model?: string): Promise<Conversation> {
  return apiRequest<Conversation>("/conversations", {
    method: "POST",
    body: model ? { model } : {},
  });
}

export function renameConversation(id: number, title: string): Promise<Conversation> {
  return apiRequest<Conversation>(`/conversations/${id}`, {
    method: "PATCH",
    body: { title },
  });
}

export function deleteConversation(id: number): Promise<{ ok: boolean }> {
  return apiRequest<{ ok: boolean }>(`/conversations/${id}`, { method: "DELETE" });
}

export function getConversationMessages(
  id: number,
): Promise<{ conversation: Conversation; messages: Message[] }> {
  return apiRequest<{ conversation: Conversation; messages: Message[] }>(
    `/conversations/${id}/messages`,
  );
}
