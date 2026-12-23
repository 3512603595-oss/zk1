import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff, KeyRound, User as UserIcon } from "lucide-react";
import { Brand } from "../components/Brand";
import { useToast } from "../components/Toast";
import { useAuth } from "../context/AuthContext";

type Mode = "password" | "apikey";

const inputClass =
  "w-full rounded-xl border border-gray-200 py-2.5 text-sm outline-none transition focus:border-[#4d6bfe] focus:ring-2 focus:ring-[#4d6bfe]/15";

export default function LoginPage() {
  const auth = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>("password");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showKey, setShowKey] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError("");
    if (mode === "password") {
      if (!username.trim() || !password) {
        setError("请输入用户名和密码");
        return;
      }
      setLoading(true);
      try {
        await auth.login(username.trim(), password);
        navigate("/", { replace: true });
      } catch (err) {
        setError(err instanceof Error ? err.message : "登录失败，请稍后重试");
      } finally {
        setLoading(false);
      }
    } else {
      if (!apiKey.trim()) {
        setError("请输入 API Key");
        return;
      }
      setLoading(true);
      try {
        const res = await auth.loginWithKey(apiKey.trim());
        toast.show(res.created ? "已根据 API Key 自动创建账号并登录" : "登录成功", "success");
        navigate("/", { replace: true });
      } catch (err) {
        setError(err instanceof Error ? err.message : "登录失败，请稍后重试");
      } finally {
        setLoading(false);
      }
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-[#f8fafc] px-4 py-10">
      <div className="w-full max-w-[400px] rounded-2xl border border-gray-100 bg-white p-8 shadow-[0_8px_30px_rgba(0,0,0,0.06)]">
        <Brand subtitle="DeepSeek 聊天页面" />

        <div className="mt-6 grid grid-cols-2 rounded-xl bg-gray-100 p-1 text-sm">
          <button
            type="button"
            onClick={() => {
              setMode("password");
              setError("");
            }}
            className={`rounded-lg py-2 font-medium transition ${
              mode === "password" ? "bg-white text-gray-900 shadow-sm" : "text-gray-500 hover:text-gray-700"
            }`}
          >
            账号登录
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("apikey");
              setError("");
            }}
            className={`rounded-lg py-2 font-medium transition ${
              mode === "apikey" ? "bg-white text-gray-900 shadow-sm" : "text-gray-500 hover:text-gray-700"
            }`}
          >
            API Key 登录
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {mode === "password" ? (
            <>
              <div>
                <span className="mb-1.5 block text-sm text-gray-600">用户名</span>
                <div className="relative">
                  <UserIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                  <input
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="请输入用户名"
                    autoComplete="username"
                    className={`${inputClass} pl-9 pr-3`}
                  />
                </div>
              </div>
              <div>
                <span className="mb-1.5 block text-sm text-gray-600">密码</span>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="请输入密码"
                    autoComplete="current-password"
                    className={`${inputClass} pl-3 pr-10`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-gray-400 hover:text-gray-600"
                    aria-label={showPassword ? "隐藏密码" : "显示密码"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>
            </>
          ) : (
            <div>
              <span className="mb-1.5 block text-sm text-gray-600">DeepSeek API Key</span>
              <div className="relative">
                <KeyRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <input
                  type={showKey ? "text" : "password"}
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-..."
                  autoComplete="off"
                  className={`${inputClass} pl-9 pr-10`}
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
                输入你的 DeepSeek API Key 即可登录；首次使用会自动为你创建账号，之后的对话与余额都使用这把 Key。
              </p>
            </div>
          )}

          {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-500">{error}</div>}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#4d6bfe] py-2.5 text-sm font-medium text-white transition hover:bg-[#3f5be8] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "登录中…" : "登录"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-gray-500">
          还没有账号？{" "}
          <Link to="/register" className="font-medium text-[#4d6bfe] hover:underline">
            立即注册
          </Link>
        </p>
      </div>
    </div>
  );
}
