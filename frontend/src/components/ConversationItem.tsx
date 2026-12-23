import { useEffect, useRef, useState } from "react";
import { Check, Pencil, Trash2, X } from "lucide-react";
import type { Conversation } from "../types";

interface ConversationItemProps {
  conversation: Conversation;
  active: boolean;
  onSelect: () => void;
  onRename: (title: string) => void;
  onDelete: () => void;
}

export function ConversationItem({
  conversation,
  active,
  onSelect,
  onRename,
  onDelete,
}: ConversationItemProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(conversation.title);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) {
      setDraft(conversation.title);
      requestAnimationFrame(() => {
        inputRef.current?.focus();
        inputRef.current?.select();
      });
    }
  }, [editing, conversation.title]);

  const commit = () => {
    const title = draft.trim();
    setEditing(false);
    if (title && title !== conversation.title) onRename(title);
  };

  if (editing) {
    return (
      <div className="flex items-center gap-1 rounded-lg bg-white px-2 py-1.5 ring-1 ring-[#4d6bfe]/40">
        <input
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              commit();
            } else if (e.key === "Escape") {
              setEditing(false);
            }
          }}
          onBlur={commit}
          maxLength={100}
          className="min-w-0 flex-1 bg-transparent text-sm text-gray-800 outline-none"
        />
        <button
          onMouseDown={(e) => {
            e.preventDefault();
            commit();
          }}
          className="rounded p-1 text-gray-400 hover:text-[#4d6bfe]"
          aria-label="保存"
        >
          <Check className="h-3.5 w-3.5" />
        </button>
        <button
          onMouseDown={(e) => {
            e.preventDefault();
            setEditing(false);
          }}
          className="rounded p-1 text-gray-400 hover:text-gray-600"
          aria-label="取消"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  return (
    <div
      onClick={onSelect}
      className={`group flex cursor-pointer items-center gap-1 rounded-lg px-3 py-2.5 text-sm transition ${
        active ? "bg-gray-200/70 text-gray-900" : "text-gray-600 hover:bg-gray-200/40"
      }`}
    >
      <span className="min-w-0 flex-1 truncate">{conversation.title}</span>
      <button
        onClick={(e) => {
          e.stopPropagation();
          setEditing(true);
        }}
        className="hidden shrink-0 rounded p-1 text-gray-400 hover:text-gray-600 group-hover:block"
        aria-label="重命名"
      >
        <Pencil className="h-3.5 w-3.5" />
      </button>
      <button
        onClick={(e) => {
          e.stopPropagation();
          onDelete();
        }}
        className="hidden shrink-0 rounded p-1 text-gray-400 hover:text-red-500 group-hover:block"
        aria-label="删除"
      >
        <Trash2 className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
