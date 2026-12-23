import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Menu } from "lucide-react";
import {
  streamChat,
  type ChatStreamDone,
  type ChatStreamError,
  type ChatStreamMeta,
} from "../api/chat";
import * as conversationsApi from "../api/conversations";
import { getBalance } from "../api/user";
import { ApiKeyDialog } from "../components/ApiKeyDialog";
import { ChatMessage } from "../components/ChatMessage";
import { Composer } from "../components/Composer";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ModelSelector } from "../components/ModelSelector";
import { Sidebar } from "../components/Sidebar";
import { useToast } from "../components/Toast";
import { useAuth } from "../context/AuthContext";
import type { BalanceInfo, Conversation, Message, ModelId, SearchEvent } from "../types";

export default function ChatPage() {
  const { user, logout } = useAuth();
  const toast = useToast();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [balance, setBalance] = useState<BalanceInfo | null>(null);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Conversation | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [apiKeyDialogOpen, setApiKeyDialogOpen] = useState(false);

  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [model, setModel] = useState<ModelId>("deepseek-flash");
  const [webSearch, setWebSearch] = useState(false);
  const [streaming, setStreaming] = useState(false);

  // v4 Pro 不支持联网搜索（实测），选中时强制关闭
  useEffect(() => {
    if (model === "deepseek-v4-pro" && webSearch) setWebSearch(false);
  }, [model, webSearch]);

  const controllerRef = useRef<AbortController | null>(null);
  const pendingRef = useRef<Promise<void> | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const nearBottomRef = useRef(true);

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeId) ?? null,
    [conversations, activeId],
  );

  const lastAssistantIndex = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      if (messages[i].role === "assistant") return i;
    }
    return -1;
  }, [messages]);

  const refreshBalance = useCallback(async () => {
    try {
      const b = await getBalance();
      setBalance(b);
    } catch {
      setBalance({
        has_api_key: Boolean(user?.has_api_key),
        valid: false,
        masked_key: user?.api_key_masked ?? null,
      });
    }
  }, [user?.has_api_key, user?.api_key_masked]);

  useEffect(() => {
    conversationsApi
      .listConversations()
      .then((res) => setConversations(res.conversations))
      .catch((err) => toast.show(err instanceof Error ? err.message : "加载会话失败"));
    refreshBalance();
    // 仅在挂载时加载一次
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const el = scrollRef.current;
    if (el && nearBottomRef.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages]);

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    nearBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  const stopAndWait = useCallback(async () => {
    if (controllerRef.current) controllerRef.current.abort();
    const p = pendingRef.current;
    if (p) {
      try {
        await p;
      } catch {
        // 忽略中止错误
      }
    }
  }, []);

  const selectConversation = useCallback(
    async (id: number) => {
      await stopAndWait();
      setActiveId(id);
      setSidebarOpen(false);
      setLoadingMessages(true);
      try {
        const res = await conversationsApi.getConversationMessages(id);
        setMessages(res.messages);
        setModel((res.conversation.model as ModelId) ?? "deepseek-flash");
      } catch (err) {
        toast.show(err instanceof Error ? err.message : "加载消息失败");
        setMessages([]);
      } finally {
        setLoadingMessages(false);
      }
    },
    [stopAndWait, toast],
  );

  const newChat = useCallback(async () => {
    await stopAndWait();
    setSidebarOpen(false);
    if (activeConversation && messages.length === 0 && activeConversation.title === "新对话") {
      return;
    }
    try {
      const conv = await conversationsApi.createConversation(model);
      setConversations((prev) => [conv, ...prev]);
      setActiveId(conv.id);
      setMessages([]);
    } catch (err) {
      toast.show(err instanceof Error ? err.message : "新建会话失败");
    }
  }, [activeConversation, messages.length, model, stopAndWait, toast]);

  const handleRename = useCallback(
    async (id: number, title: string) => {
      const trimmed = title.trim();
      if (!trimmed) return;
      const old = conversations.find((c) => c.id === id);
      if (!old || old.title === trimmed) return;
      setConversations((list) => list.map((c) => (c.id === id ? { ...c, title: trimmed } : c)));
      try {
        const conv = await conversationsApi.renameConversation(id, trimmed);
        setConversations((list) => list.map((c) => (c.id === id ? conv : c)));
      } catch (err) {
        setConversations((list) => list.map((c) => (c.id === id ? old : c)));
        toast.show(err instanceof Error ? err.message : "重命名失败");
      }
    },
    [conversations, toast],
  );

  const confirmDelete = useCallback(async () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    setDeleteTarget(null);
    if (target.id === activeId) await stopAndWait();
    try {
      await conversationsApi.deleteConversation(target.id);
      setConversations((list) => list.filter((c) => c.id !== target.id));
      if (activeId === target.id) {
        setActiveId(null);
        setMessages([]);
      }
    } catch (err) {
      toast.show(err instanceof Error ? err.message : "删除失败");
    }
  }, [activeId, deleteTarget, stopAndWait, toast]);

  const makeHandlers = useCallback(
    (index: number, conversationId: number) => {
      const apply = (updater: (m: Message) => Message) => {
        setMessages((prev) => prev.map((m, i) => (i === index ? updater(m) : m)));
      };
      const onMeta = (d: ChatStreamMeta) => {
        if (d.user_message_id != null && index > 0) {
          const userIndex = index - 1;
          setMessages((prev) =>
            prev.map((m, i) => (i === userIndex ? { ...m, id: d.user_message_id } : m)),
          );
        }
      };
      const onReasoning = (d: { delta: string }) => {
        apply((m) => ({
          ...m,
          reasoning_content: (m.reasoning_content ?? "") + d.delta,
          reasoningStartedAt: m.reasoningStartedAt ?? Date.now(),
        }));
      };
      const onContent = (d: { delta: string }) => {
        apply((m) => {
          const next: Message = { ...m, content: m.content + d.delta };
          if (m.reasoningStartedAt != null && m.reasoningSeconds == null) {
            next.reasoningSeconds = Math.max(
              1,
              Math.round((Date.now() - m.reasoningStartedAt) / 1000),
            );
          }
          return next;
        });
      };
      const onSearch = (d: SearchEvent) => {
        apply((m) => ({ ...m, searchEvents: [...(m.searchEvents ?? []), d] }));
      };
      const onDone = (d: ChatStreamDone) => {
        apply((m) => ({
          ...m,
          id: d.assistant_message_id,
          status: "done",
          streaming: false,
          annotations: d.annotations ?? null,
          finish_reason: d.finish_reason ?? null,
          reasoningSeconds:
            m.reasoningSeconds ??
            (m.reasoningStartedAt != null
              ? Math.max(1, Math.round((Date.now() - m.reasoningStartedAt) / 1000))
              : undefined),
        }));
        const title = d.title;
        setConversations((list) => {
          const updated = list.map((c) =>
            c.id === conversationId
              ? { ...c, title: title ?? c.title, updated_at: new Date().toISOString() }
              : c,
          );
          const target = updated.find((c) => c.id === conversationId);
          return target
            ? [target, ...updated.filter((c) => c.id !== conversationId)]
            : updated;
        });
        void refreshBalance();
      };
      const onError = (d: ChatStreamError) => {
        apply((m) => ({ ...m, status: "error", streaming: false, error: d.message }));
      };
      return { onMeta, onReasoning, onContent, onSearch, onDone, onError };
    },
    [refreshBalance],
  );

  const send = useCallback(async () => {
    const text = input.trim();
    if (!text || streaming) return;
    if (!user?.has_api_key) {
      toast.show("请先设置 DeepSeek API Key", "error");
      setApiKeyDialogOpen(true);
      return;
    }

    let cid = activeId;
    if (cid == null) {
      try {
        const conv = await conversationsApi.createConversation(model);
        cid = conv.id;
        setConversations((prev) => [conv, ...prev]);
        setActiveId(conv.id);
      } catch (err) {
        toast.show(err instanceof Error ? err.message : "新建会话失败");
        return;
      }
    }

    const userIndex = messages.length;
    const assistantIndex = messages.length + 1;
    const useWebSearch = webSearch && model === "deepseek-flash";
    const userMsg: Message = { id: null, role: "user", content: text };
    const placeholder: Message = {
      id: null,
      role: "assistant",
      content: "",
      reasoning_content: "",
      streaming: true,
      status: "streaming",
      model,
      thinking_enabled: thinking,
      web_search_enabled: useWebSearch,
    };
    nearBottomRef.current = true;
    setMessages((prev) => [...prev, userMsg, placeholder]);
    setInput("");
    setStreaming(true);

    const ctrl = new AbortController();
    controllerRef.current = ctrl;
    const handlers = makeHandlers(assistantIndex, cid);

    const promise = (async () => {
      try {
        await streamChat(
          { conversation_id: cid, content: text, model, thinking, web_search: useWebSearch },
          handlers,
          ctrl.signal,
        );
      } catch (err) {
        if ((err as Error).name === "AbortError") {
          setMessages((prev) => {
            const target = prev[assistantIndex];
            if (!target) return prev;
            const hasAnything = Boolean(
              target.content ||
                target.reasoning_content ||
                (target.searchEvents && target.searchEvents.length > 0),
            );
            if (!hasAnything) {
              return prev.filter((_, i) => i !== assistantIndex);
            }
            return prev.map((m, i) =>
              i === assistantIndex ? { ...m, status: "stopped", streaming: false } : m,
            );
          });
        } else {
          const message = err instanceof Error ? err.message : "发送失败，请稍后重试";
          setMessages((prev) =>
            prev.filter((_, i) => i !== assistantIndex && i !== userIndex),
          );
          setInput(text);
          toast.show(message, "error");
        }
      } finally {
        setStreaming(false);
        controllerRef.current = null;
        pendingRef.current = null;
      }
    })();
    pendingRef.current = promise;
  }, [activeId, input, makeHandlers, messages.length, model, streaming, thinking, toast, user?.has_api_key, webSearch]);

  const regenerate = useCallback(async () => {
    if (streaming || activeId == null) return;
    const targetIndex = lastAssistantIndex;
    const last = messages[targetIndex];
    if (targetIndex < 0 || !last || last.role !== "assistant") return;
    if (!user?.has_api_key) {
      toast.show("请先设置 DeepSeek API Key", "error");
      setApiKeyDialogOpen(true);
      return;
    }
    const conversationId = activeId;
    const placeholder: Message = {
      ...last,
      content: "",
      reasoning_content: "",
      annotations: null,
      finish_reason: null,
      error: undefined,
      streaming: true,
      status: "streaming",
      reasoningStartedAt: undefined,
      reasoningSeconds: undefined,
      searchEvents: [],
    };
    nearBottomRef.current = true;
    setMessages((prev) => prev.map((m, i) => (i === targetIndex ? placeholder : m)));
    setStreaming(true);

    const ctrl = new AbortController();
    controllerRef.current = ctrl;
    const handlers = makeHandlers(targetIndex, conversationId);

    const promise = (async () => {
      try {
        await streamChat({ conversation_id: conversationId, regenerate: true }, handlers, ctrl.signal);
      } catch (err) {
        if ((err as Error).name === "AbortError") {
          setMessages((prev) =>
            prev.map((m, i) =>
              i === targetIndex ? { ...m, status: "stopped", streaming: false } : m,
            ),
          );
        } else {
          const message = err instanceof Error ? err.message : "重新生成失败";
          setMessages((prev) => prev.map((m, i) => (i === targetIndex ? last : m)));
          toast.show(message, "error");
        }
      } finally {
        setStreaming(false);
        controllerRef.current = null;
        pendingRef.current = null;
      }
    })();
    pendingRef.current = promise;
  }, [activeId, lastAssistantIndex, makeHandlers, messages, streaming, toast, user?.has_api_key]);

  const stop = useCallback(() => {
    controllerRef.current?.abort();
  }, []);

  const handleModelChange = useCallback(
    (id: ModelId) => {
      if (id === "deepseek-v4-pro" && webSearch) {
        setWebSearch(false);
        toast.show("联网搜索仅支持 DeepSeek-V4.1-Flash 模型", "error");
      }
      setModel(id);
    },
    [toast, webSearch],
  );

  const handleApiKeySaved = useCallback((b: BalanceInfo) => {
    setBalance(b);
  }, []);

  return (
    <div className="flex h-full bg-white">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-20 bg-black/30 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}
      <div className={sidebarOpen ? "fixed inset-y-0 left-0 z-30 flex" : "hidden md:flex"}>
        <Sidebar
          conversations={conversations}
          activeId={activeId}
          onSelect={selectConversation}
          onNew={newChat}
          onRename={handleRename}
          onDelete={(id) => {
            const conv = conversations.find((c) => c.id === id);
            if (conv) setDeleteTarget(conv);
          }}
          balance={balance}
          onLogout={logout}
          username={user?.username ?? ""}
          onOpenApiKey={() => setApiKeyDialogOpen(true)}
        />
      </div>

      <main className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-12 items-center border-b border-gray-100 px-3 md:hidden">
          <button
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-2 text-gray-600 hover:bg-gray-100"
            aria-label="打开会话列表"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="ml-2 truncate text-sm font-medium text-gray-700">
            {activeConversation?.title ?? "DeepSeek"}
          </span>
        </div>

        {loadingMessages ? (
          <div className="flex flex-1 items-center justify-center text-sm text-gray-400">
            加载中…
          </div>
        ) : (
          <>
            <div ref={scrollRef} onScroll={handleScroll} className="flex-1 overflow-y-auto">
              {messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center gap-3 px-4 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#4d6bfe] text-2xl font-bold text-white">
                    D
                  </div>
                  <h1 className="text-xl font-semibold text-gray-900">
                    我是 DeepSeek，很高兴见到你！
                  </h1>
                  <p className="text-sm text-gray-400">
                    我可以帮你写作、编程、学习与解答各种问题
                  </p>
                </div>
              ) : (
                <div className="mx-auto max-w-[820px] space-y-6 px-4 py-6">
                  {messages.map((m, i) => (
                    <ChatMessage
                      key={m.id ?? `${m.role}-${i}`}
                      message={m}
                      isLastAssistant={m.role === "assistant" && i === lastAssistantIndex}
                      streaming={streaming && i === lastAssistantIndex}
                      onRegenerate={regenerate}
                    />
                  ))}
                </div>
              )}
            </div>

            <Composer
              value={input}
              onChange={setInput}
              onSend={send}
              onStop={stop}
              streaming={streaming}
              thinking={thinking}
              onThinkingChange={setThinking}
              webSearch={webSearch}
              onWebSearchChange={setWebSearch}
              webSearchDisabled={model === "deepseek-v4-pro"}
              hint={model === "deepseek-v4-pro" ? "联网搜索仅支持 DeepSeek-V4.1-Flash 模型" : null}
              centerSlot={
                <ModelSelector value={model} onChange={handleModelChange} disabled={streaming} />
              }
            />
          </>
        )}
      </main>

      {deleteTarget && (
        <ConfirmDialog
          title="删除会话"
          message={`确定删除「${deleteTarget.title}」吗？删除后不可恢复。`}
          confirmText="删除"
          danger
          onCancel={() => setDeleteTarget(null)}
          onConfirm={confirmDelete}
        />
      )}

      <ApiKeyDialog
        open={apiKeyDialogOpen}
        onClose={() => setApiKeyDialogOpen(false)}
        onSaved={handleApiKeySaved}
      />
    </div>
  );
}
