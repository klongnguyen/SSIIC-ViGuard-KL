import { useState } from "react";
import { ApiError, login, type Session } from "../api";

export function Login({ onLogin, notice }: { onLogin: (s: Session) => void; notice?: string | null }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await login(username, password));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Không đăng nhập được");
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold text-teal-800">ViGuard</h1>
          <p className="text-sm text-slate-600">Che dữ liệu cá nhân và bí mật doanh nghiệp trước khi tài liệu rời khỏi máy</p>
        </div>
        {notice && <p className="rounded bg-amber-50 p-2 text-sm text-amber-900">{notice}</p>}
        <label className="block text-sm">
          Tên đăng nhập
          <input autoFocus required autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label className="block text-sm">
          Mật khẩu
          <input required type="password" autoComplete="current-password" value={password}
            onChange={(e) => setPassword(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        {error && <p className="rounded bg-rose-50 p-2 text-sm text-rose-800">{error}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-teal-700 py-2 font-medium text-white disabled:opacity-50">
          {busy ? "Đang đăng nhập…" : "Đăng nhập"}
        </button>
      </form>
    </div>
  );
}
