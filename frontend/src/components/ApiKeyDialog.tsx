import { useEffect, useState } from "react";
import { Eye, EyeOff, KeyRound, X } from "lucide-react";
import { updateApiKey } from "../api/user";
import { useAuth } from "../context/AuthContext";
import type { BalanceInfo } from "../types";
import { useToast } from "./Toast";

interface ApiKeyDialogProps {
  open: boolean;
  onClose(): void;
  onSaved(balance: BalanceInfo): void;
}

export function ApiKeyDialog({ open, onClose, onSaved }: ApiKeyDialogProps) {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (open) {
      setApiKey("");
      setShowKey(false);
      setError("");
      setLoading(false);
    }
  }, [open]);

  if (!open) return null;

  const submit = async () => {
    const key = apiKey.trim();
    if (!key) {
      setError("请输入 API Key");
      return;
    }
    if (loading) return;
    setLoading(true);
    setError("");
    try {
      const res = await updateApiKey(key);
      updateUser({ has_api_key: true, api_key_masked: res.masked_key ?? null });
      toast.show("API Key 已保存", "success");
      onSaved(res);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 px-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-base font-semibold text-gray-900">
            <KeyRound className="h-4 w-4 text-[#4d6bfe]" />
            {user?.has_api_key ? "更换 API Key" : "设置 API Key"}
          </h3>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
            aria-label="关闭"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {user?.api_key_masked && (
          <div className="mt-4 rounded-lg bg-gray-50 px-3 py-2 text-xs text-gray-500">
            当前绑定的 Key：<span className="font-mono text-gray-700">{user.api_key_masked}</span>
          </div>
        )}

        <div className="mt-4">
          <label className="mb-1.5 block text-sm text-gray-600">新的 API Key</label>
          <div className="relative">
            <input
              type={showKey ? "text" : "password"}
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  void submit();
                }
              }}
              placeholder="sk-..."
              autoComplete="off"
              className="w-full rounded-xl border border-gray-200 py-2.5 pl-3 pr-10 text-sm outline-none transition focus:border-[#4d6bfe] focus:ring-2 focus:ring-[#4d6bfe]/15"
            />
            <button
              type="button"
              onClick={() => setShowKey((v) => !v)}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-gray-400 hover:text-gray-600"
              aria-label={showKey ? "隐藏 API Key" : "显示 API Key"}
            >
              {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          <p className="mt-2 text-xs leading-5 text-gray-500">
            API Key 仅保存在服务端（用于调用 DeepSeek API 与查询余额）。可在
            platform.deepseek.com 获取你的 API Key。
          </p>
        </div>

        {error && (
          <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-500">{error}</div>
        )}

        <div className="mt-5 flex justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 hover:bg-gray-50"
          >
            取消
          </button>
          <button
            onClick={() => void submit()}
            disabled={loading || !apiKey.trim()}
            className="rounded-lg bg-[#4d6bfe] px-4 py-2 text-sm font-medium text-white transition hover:bg-[#3f5be8] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "保存中…" : "保存"}
          </button>
        </div>
      </div>
    </div>
  );
}
