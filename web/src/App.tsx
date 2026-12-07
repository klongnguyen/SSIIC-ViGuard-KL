import { useEffect, useState } from "react";
import { setAuth, type Session } from "./api";
import { Login } from "./components/Login";
import { PolicyPage } from "./components/PolicyPage";
import { Workspace } from "./components/Workspace";

type Page = "work" | "policy";

const ROLE: Record<string, string> = { Staff: "Nhân viên", PolicyAdmin: "Quản trị chính sách", SysAdmin: "Quản trị hệ thống" };

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [page, setPage] = useState<Page>("work");
  const [notice, setNotice] = useState<string | null>(null);

  function logout(message: string | null = null) {
    setAuth(null);
    setSession(null); // gỡ các màn hình: nội dung tài liệu trong bộ nhớ trang bị xóa theo
    setPage("work");
    setNotice(message);
  }

  useEffect(() => {
    if (!session) return;
    const expired = () => logout("Phiên đăng nhập đã hết hạn, hãy đăng nhập lại");
    setAuth(session.token, expired);
    const timer = setTimeout(expired, Math.max(session.expiresAt - Date.now(), 0));
    return () => clearTimeout(timer);
  }, [session]);

  if (!session) {
    return (
      <Login
        notice={notice}
        onLogin={(s) => {
          setAuth(s.token);
          setNotice(null);
          setSession(s);
        }}
      />
    );
  }

  const { user } = session;
  const isAdmin = user.role === "PolicyAdmin" && user.dept_id !== null;
  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
          <span className="text-xl font-bold text-teal-800">ViGuard</span>
          <nav className="flex gap-1 text-sm">
            <button type="button" onClick={() => setPage("work")}
              className={`rounded-lg px-3 py-1.5 ${page === "work" ? "bg-teal-50 font-medium text-teal-800" : "text-slate-600"}`}>
              Che tài liệu
            </button>
            {isAdmin && (
              <button type="button" onClick={() => setPage("policy")}
                className={`rounded-lg px-3 py-1.5 ${page === "policy" ? "bg-teal-50 font-medium text-teal-800" : "text-slate-600"}`}>
                Chính sách phòng
              </button>
            )}
          </nav>
          <span className="ml-auto text-sm text-slate-600">
            {user.username} · {ROLE[user.role] ?? user.role}
          </span>
          <button type="button" onClick={() => logout()} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">
            Đăng xuất
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        {page === "policy" && isAdmin ? <PolicyPage dept={user.dept_id!} /> : <Workspace />}
        <p className="mt-8 text-center text-xs text-slate-400">
          Tài liệu được xử lý trên máy này và không được lưu lại. Nhật ký chỉ ghi số lượng thông tin đã che, không ghi nội dung.
        </p>
      </main>
    </div>
  );
}
