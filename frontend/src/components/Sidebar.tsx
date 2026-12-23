import { Plus } from "lucide-react";
import type { BalanceInfo, Conversation } from "../types";
import { formatBalanceText } from "../utils/format";
import { ConversationItem } from "./ConversationItem";

interface SidebarProps {
  conversations: Conversation[];
  activeId: number | null;
  onSelect: (id: number) => void;
  onNew: () => void;
  onRename: (id: number, title: string) => void;
  onDelete: (id: number) => void;
  balance: BalanceInfo | null;
  onLogout: () => void;
  username: string;
  onOpenApiKey?: () => void;
}

export function Sidebar({
  conversations,
  activeId,
  onSelect,
  onNew,
  onRename,
  onDelete,
  balance,
  onLogout,
  username,
  onOpenApiKey,
}: SidebarProps) {
  return (
    <aside className="flex h-full w-[260px] shrink-0 flex-col border-r border-gray-200 bg-[#f9fafb]">
      <div className="p-3">
        <button
          onClick={onNew}
          className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-gray-200 bg-white py-2.5 text-sm font-medium text-gray-700 transition hover:border-gray-300 hover:bg-gray-50"
        >
          <Plus className="h-4 w-4" />
          新建对话
        </button>
      </div>

      <div className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-2">
        {conversations.length === 0 ? (
          <p className="px-3 py-6 text-center text-xs leading-5 text-gray-400">
            还没有会话
            <br />
            点击「新建对话」开始吧
          </p>
        ) : (
          conversations.map((c) => (
            <ConversationItem
              key={c.id}
              conversation={c}
              active={c.id === activeId}
              onSelect={() => onSelect(c.id)}
              onRename={(title) => onRename(c.id, title)}
              onDelete={() => onDelete(c.id)}
            />
          ))
        )}
      </div>

      <div className="border-t border-gray-200/70 p-3">
        <div className="px-1 text-xs text-gray-500">余额：{formatBalanceText(balance)}</div>
        {onOpenApiKey && (
          <button
            onClick={onOpenApiKey}
            className="mt-2 w-full rounded-lg py-1.5 text-center text-xs font-medium text-[#4d6bfe] hover:bg-blue-50"
          >
            更换 API Key
          </button>
        )}
        <div className="mt-2 flex items-center justify-between gap-2 px-1 text-xs text-gray-500">
          <span className="truncate">{username}</span>
          <button onClick={onLogout} className="shrink-0 text-gray-400 hover:text-gray-600">
            退出
          </button>
        </div>
      </div>
    </aside>
  );
}
