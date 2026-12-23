import { useCallback, useEffect, useMemo, useState } from "react";
import { Menu } from "lucide-react";
import * as conversationsApi from "../api/conversations";
import { getBalance } from "../api/user";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Sidebar } from "../components/Sidebar";
import { useToast } from "../components/Toast";
import { useAuth } from "../context/AuthContext";
import type { BalanceInfo, Conversation, Message } from "../types";

function MessageBubble({ message }: { message: Message }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] whitespace-pre-wrap break-words rounded-2xl bg-[#eff6ff] px-4 py-2.5 text-[15px] leading-7 text-gray-900">
          {message.content}
        </div>
      </div>
    );
  }
  return (
    <div className="whitespace-pre-wrap break-words text-[15px] leading-7 text-gray-800">
      {message.content}
    </div>
  );
}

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

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeId) ?? null,
    [conversations, activeId],
  );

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
      .catch((err) =>
        toast.show(err instanceof Error ? err.message : "加载会话失败"),
      );
    refreshBalance();
    // 仅在挂载时加载一次
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectConversation = useCallback(
    async (id: number) => {
      setActiveId(id);
      setSidebarOpen(false);
      setLoadingMessages(true);
      try {
        const res = await conversationsApi.getConversationMessages(id);
        setMessages(res.messages);
      } catch (err) {
        toast.show(err instanceof Error ? err.message : "加载消息失败");
        setMessages([]);
      } finally {
        setLoadingMessages(false);
      }
    },
    [toast],
  );

  const newChat = useCallback(async () => {
    setSidebarOpen(false);
    if (activeConversation && messages.length === 0 && activeConversation.title === "新对话") {
      // 已经是一个空的「新对话」，不重复创建
      return;
    }
    try {
      const conv = await conversationsApi.createConversation();
      setConversations((prev) => [conv, ...prev]);
      setActiveId(conv.id);
      setMessages([]);
    } catch (err) {
      toast.show(err instanceof Error ? err.message : "新建会话失败");
    }
  }, [activeConversation, messages.length, toast]);

  const handleRename = useCallback(
    async (id: number, title: string) => {
      const trimmed = title.trim();
      if (!trimmed) return;
      const old = conversations.find((c) => c.id === id);
      if (!old || old.title === trimmed) return;
      setConversations((list) =>
        list.map((c) => (c.id === id ? { ...c, title: trimmed } : c)),
      );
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
  }, [activeId, deleteTarget, toast]);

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
        ) : messages.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 px-4 text-center">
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
          <div className="flex-1 overflow-y-auto">
            <div className="mx-auto max-w-[820px] space-y-6 px-4 py-6">
              {messages.map((m) => (
                <MessageBubble key={m.id ?? `${m.role}-${m.content.slice(0, 12)}`} message={m} />
              ))}
            </div>
          </div>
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
    </div>
  );
}
