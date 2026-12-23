import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff, User as UserIcon } from "lucide-react";
import { Brand } from "../components/Brand";
import { useAuth } from "../context/AuthContext";

const inputClass =
  "w-full rounded-xl border border-gray-200 py-2.5 text-sm outline-none transition focus:border-[#4d6bfe] focus:ring-2 focus:ring-[#4d6bfe]/15";
const USERNAME_RE = /^[\w一-鿿]{3,20}$/;

export default function RegisterPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError("");
    const name = username.trim();
    if (!USERNAME_RE.test(name)) {
      setError("用户名须为 3-20 位字母、数字、下划线或中文，且不含空白");
      return;
    }
    if (password.length < 6 || password.length > 64) {
      setError("密码长度须为 6-64 个字符");
      return;
    }
    if (password !== confirm) {
      setError("两次输入的密码不一致");
      return;
    }
    setLoading(true);
    try {
      await auth.register(name, password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "注册失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-[#f8fafc] px-4 py-10">
      <div className="w-full max-w-[400px] rounded-2xl border border-gray-100 bg-white p-8 shadow-[0_8px_30px_rgba(0,0,0,0.06)]">
        <Brand subtitle="创建你的账号" />

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <span className="mb-1.5 block text-sm text-gray-600">用户名</span>
            <div className="relative">
              <UserIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="3-20 位字母、数字、下划线或中文"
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
                placeholder="至少 6 位"
                autoComplete="new-password"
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
          <div>
            <span className="mb-1.5 block text-sm text-gray-600">确认密码</span>
            <input
              type={showPassword ? "text" : "password"}
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="再次输入密码"
              autoComplete="new-password"
              className={`${inputClass} px-3`}
            />
          </div>

          {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-500">{error}</div>}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#4d6bfe] py-2.5 text-sm font-medium text-white transition hover:bg-[#3f5be8] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "注册中…" : "注册"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-gray-500">
          已有账号？{" "}
          <Link to="/login" className="font-medium text-[#4d6bfe] hover:underline">
            去登录
          </Link>
        </p>
      </div>
    </div>
  );
}
