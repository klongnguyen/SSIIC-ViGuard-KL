import type { Suspect } from "../api";
import { label } from "../entities";

type Props = { text: string; suspects: Suspect[]; onAccept: (s: Suspect) => void; onDismiss: (s: Suspect) => void; onAcceptAll: () => void };

/** Ngữ cảnh quanh chỗ nghi ngờ, để người duyệt biết nó nằm ở đâu trong tài liệu. */
function around(text: string, s: Suspect): [string, string, string] {
  const from = Math.max(0, s.start - 24);
  const to = Math.min(text.length, s.end + 24);
  const flat = (t: string) => t.replace(/\s+/g, " ");
  return [(from > 0 ? "…" : "") + flat(text.slice(from, s.start)), flat(text.slice(s.start, s.end)), flat(text.slice(s.end, to)) + (to < text.length ? "…" : "")];
}

/** Chỗ cần bạn xem lại, chưa che: bấm "Che" thì thêm vào danh sách che, "Bỏ qua" thì thôi. */
export function SuspectPanel({ text, suspects, onAccept, onDismiss, onAcceptAll }: Props) {
  return (
    <div className="rounded-lg border border-amber-400 bg-amber-50 p-3 text-sm">
      <div className="mb-2 flex items-center gap-2">
        <p className="font-medium text-amber-900">Cần bạn xem lại ({suspects.length})</p>
        {suspects.length > 1 && (
          <button type="button" onClick={onAcceptAll} className="ml-auto text-xs text-amber-900 underline">
            Che tất cả
          </button>
        )}
      </div>
      {suspects.length === 0 ? (
        <p className="text-xs text-amber-900">Đã xử lý hết các chỗ cần xem lại.</p>
      ) : (
        <ul className="max-h-80 space-y-2 overflow-auto">
          {suspects.map((s) => {
            const [before, mid, after] = around(text, s);
            return (
              <li key={`${s.start}-${s.end}`} className="rounded border border-amber-200 bg-white p-2">
                <div className="flex items-center gap-2 text-xs">
                  <span className="rounded bg-amber-200 px-1.5 text-amber-950">{label(s.type)}</span>
                </div>
                <p className="mt-1 break-words text-slate-600">
                  {before}
                  <b className="rounded bg-amber-100 px-0.5 text-slate-900 underline decoration-amber-600 decoration-dashed">{mid}</b>
                  {after}
                </p>
                <div className="mt-1 flex gap-2">
                  <button type="button" onClick={() => onAccept(s)} className="rounded bg-slate-800 px-2 py-0.5 text-xs text-white">
                    Che
                  </button>
                  <button type="button" onClick={() => onDismiss(s)} className="rounded border border-slate-300 px-2 py-0.5 text-xs">
                    Bỏ qua
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
