import { useEffect, useState } from "react";
import { ApiError, anonymizeText, maskFile, scanFile, scanText, type Entity, type MaskedFile, type Mode } from "../api";
import { addManual, keyOf } from "../entities";
import { EntityList } from "./EntityList";
import { Highlighted } from "./Highlighted";

type Source = "text" | "file";
type Result = { text?: string; file?: MaskedFile };

const MAX_MB = 20;

function stamp(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}`;
}

/** Tên tệp tải về không lặp tên tệp gốc: tên gốc thường chứa tên khách hàng, dự án. */
function download(blob: Blob, ext: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `viguard-da-che-${stamp()}.${ext}`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Workspace() {
  const [source, setSource] = useState<Source>("text");
  const [input, setInput] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState<string | null>(null); // chữ đã chuẩn hóa từ máy chủ; vị trí tính trên chuỗi này
  const [entities, setEntities] = useState<Entity[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [excluded, setExcluded] = useState<Set<string>>(new Set());
  const [mode, setMode] = useState<Mode>("reversible");
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  // Rời màn hình (đăng xuất) thì xóa nội dung khỏi bộ nhớ của trang
  useEffect(() => () => reset(true), []); // eslint-disable-line react-hooks/exhaustive-deps

  function reset(all = false) {
    setText(null);
    setEntities([]);
    setWarnings([]);
    setExcluded(new Set());
    setResult(null);
    setError(null);
    if (all) {
      setInput("");
      setFile(null);
    }
  }

  async function run<T>(what: string, job: () => Promise<T>): Promise<T | undefined> {
    setBusy(what);
    setError(null);
    try {
      return await job();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Có lỗi không mong muốn");
    } finally {
      setBusy(null);
    }
  }

  async function scan() {
    reset();
    const r = await run("Đang quét…", () => (source === "text" ? scanText(input) : scanFile(file!)));
    if (!r) return;
    setText(r.text);
    setEntities(r.entities);
    setWarnings(r.warnings ?? []);
  }

  const chosen = entities.filter((e) => !excluded.has(keyOf(e)));

  async function mask() {
    if (text === null) return;
    if (source === "text") {
      const masked = await run("Đang che…", () => anonymizeText(text, chosen, mode));
      if (masked !== undefined) setResult({ text: masked });
    } else {
      const out = await run("Đang che tệp…", () => maskFile(file!, chosen, mode));
      if (out) {
        setResult({ file: out });
        download(out.blob, "docx");
      }
    }
  }

  function toggle(e: Entity) {
    const next = new Set(excluded);
    const k = keyOf(e);
    if (next.has(k)) next.delete(k);
    else next.add(k);
    setExcluded(next);
  }

  function pickFile(f: File | undefined) {
    reset();
    if (!f) return setFile(null);
    if (!f.name.toLowerCase().endsWith(".docx")) return setError("Vòng Loại chỉ nhận tệp .docx");
    if (f.size > MAX_MB * 1024 * 1024) return setError(`Tệp tối đa ${MAX_MB} MB`);
    setFile(f);
  }

  const canScan = source === "text" ? input.trim().length > 0 : file !== null;

  return (
    <div className="space-y-5">
      {/* Bước 1: nguồn */}
      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <h2 className="mr-auto text-lg font-semibold">1. Tài liệu cần che</h2>
          {(["text", "file"] as Source[]).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => {
                setSource(s);
                reset();
              }}
              className={`rounded-full px-3 py-1 text-sm ${source === s ? "bg-teal-700 text-white" : "bg-slate-100 text-slate-700"}`}
            >
              {s === "text" ? "Dán văn bản" : "Tải tệp .docx"}
            </button>
          ))}
        </div>
        {source === "text" ? (
          <textarea
            value={input}
            onChange={(e) => {
              setInput(e.target.value);
              if (text !== null) reset();
            }}
            rows={8}
            placeholder="Dán nội dung hợp đồng, email, báo giá… cần che trước khi gửi cho đối tác hoặc công cụ AI"
            className="w-full rounded-lg border border-slate-300 p-3 font-mono text-sm focus:outline-teal-700"
          />
        ) : (
          <label
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              pickFile(e.dataTransfer.files[0]);
            }}
            className="flex cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border-2 border-dashed border-slate-300 p-8 text-center hover:border-teal-600"
          >
            <input type="file" accept=".docx" className="hidden" onChange={(e) => pickFile(e.target.files?.[0])} />
            <span className="font-medium">{file ? file.name : "Kéo thả tệp .docx vào đây hoặc bấm để chọn"}</span>
            <span className="text-sm text-slate-500">
              Tệp được xử lý ngay trên máy này, không lưu lại. Tối đa {MAX_MB} MB. Che cả đầu/chân trang, bảng, chú thích,
              bình luận, siêu dữ liệu.
            </span>
          </label>
        )}
        <div className="mt-3 flex items-center gap-3">
          <button
            type="button"
            disabled={!canScan || busy !== null}
            onClick={scan}
            className="rounded-lg bg-teal-700 px-4 py-2 font-medium text-white disabled:opacity-40"
          >
            Quét thông tin nhạy cảm
          </button>
          <button type="button" onClick={() => reset(true)} className="text-sm text-slate-600 underline">
            Xóa hết
          </button>
          {busy && <span className="text-sm text-slate-600">{busy}</span>}
        </div>
        {error && <p className="mt-3 rounded bg-rose-50 p-2 text-sm text-rose-800">{error}</p>}
      </section>

      {/* Bước 2: xem lại */}
      {text !== null && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="mb-1 text-lg font-semibold">2. Xem lại trước khi che</h2>
          <p className="mb-3 text-sm text-slate-600">
            Bấm vào chỗ tô màu để bỏ chọn nếu hệ thống bắt nhầm. Bôi đen để tự đánh dấu chỗ bị bỏ sót.
          </p>
          {warnings.map((w) => (
            <p key={w} className="mb-2 rounded bg-amber-50 p-2 text-sm text-amber-900">
              ⚠ {w}
            </p>
          ))}
          <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
            <Highlighted
              text={text}
              entities={entities}
              excluded={excluded}
              onToggle={toggle}
              onAdd={(s, e, t) => {
                setEntities(addManual(text, entities, s, e, t));
                setResult(null);
              }}
            />
            <EntityList entities={entities} excluded={excluded} onChange={setExcluded} />
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-4">
            <fieldset className="flex gap-4 text-sm">
              <label className="flex items-center gap-1">
                <input type="radio" checked={mode === "reversible"} onChange={() => setMode("reversible")} />
                Thay bằng mã theo loại <code className="rounded bg-slate-100 px-1">[HO_TEN_1]</code>
              </label>
              <label className="flex items-center gap-1">
                <input type="radio" checked={mode === "redact"} onChange={() => setMode("redact")} />
                Che kín <code className="rounded bg-slate-100 px-1">[DA_CHE]</code>
              </label>
            </fieldset>
            <button
              type="button"
              disabled={busy !== null}
              onClick={mask}
              className="ml-auto rounded-lg bg-teal-700 px-4 py-2 font-medium text-white disabled:opacity-40"
            >
              {source === "text" ? `Che ${chosen.length} chỗ` : `Che ${chosen.length} chỗ và tải tệp .docx`}
            </button>
          </div>
        </section>
      )}

      {/* Bước 3: kết quả */}
      {result && text !== null && (
        <section className="rounded-xl border border-teal-200 bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-lg font-semibold">3. Bản đã che</h2>
          {result.text !== undefined && (
            <>
              <div className="grid gap-4 lg:grid-cols-2">
                <div>
                  <h3 className="mb-1 text-sm font-medium text-slate-600">Bản gốc (chỉ hiện trên máy bạn)</h3>
                  <Highlighted text={text} entities={chosen} maxHeight="max-h-[50vh]" />
                </div>
                <div>
                  <h3 className="mb-1 text-sm font-medium text-slate-600">Bản đã che (mang đi được)</h3>
                  <div className="max-h-[50vh] overflow-auto whitespace-pre-wrap break-words rounded-lg border border-teal-300 bg-teal-50 p-4 leading-7">
                    {result.text}
                  </div>
                </div>
              </div>
              <div className="mt-3 flex gap-3">
                <button
                  type="button"
                  className="rounded-lg bg-slate-800 px-4 py-2 text-white"
                  onClick={async () => {
                    await navigator.clipboard.writeText(result.text!);
                    setCopied(true);
                    setTimeout(() => setCopied(false), 2000);
                  }}
                >
                  {copied ? "Đã sao chép" : "Sao chép bản đã che"}
                </button>
                <button
                  type="button"
                  className="rounded-lg border border-slate-300 px-4 py-2"
                  onClick={() => download(new Blob([result.text!], { type: "text/plain;charset=utf-8" }), "txt")}
                >
                  Tải tệp .txt
                </button>
              </div>
            </>
          )}
          {result.file && (
            <div className="space-y-2 text-sm">
              <p>
                Đã che <b>{result.file.count}</b> chỗ và tải về tệp <code>viguard-da-che-….docx</code>. Tên tệp không
                lặp tên gốc, vì tên gốc có thể chứa tên khách hàng.
              </p>
              {result.file.warnings.map((w) => (
                <p key={w} className="rounded bg-amber-50 p-2 text-amber-900">
                  ⚠ {w}
                </p>
              ))}
              <button
                type="button"
                className="rounded-lg border border-slate-300 px-4 py-2"
                onClick={() => download(result.file!.blob, "docx")}
              >
                Tải lại tệp
              </button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
