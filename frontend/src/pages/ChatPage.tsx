import { useAuth } from "../context/AuthContext";

export default function ChatPage() {
  const { user, logout } = useAuth();
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4">
      <h1 className="text-2xl font-semibold text-gray-900">DeepSeek 聊天页面</h1>
      <p className="text-gray-500">欢迎，{user?.username}</p>
      <button
        onClick={logout}
        className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 hover:bg-gray-50"
      >
        退出登录
      </button>
    </div>
  );
}
