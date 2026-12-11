import { useRef, useState } from "react";
import type { Entity, Suspect } from "../api";
import { MANUAL_TYPES, colorFor, keyOf, label, pieces, previewLabels } from "../entities";

type Props = {
  text: string;
  entities: Entity[];
  suspects?: Suspect[];   // chỗ cần xem lại: gạch chân nét đứt phần chưa che, không đổi gì ở danh sách che
  excluded?: Set<string>;
  onToggle?: (e: Entity) => void;
  onAdd?: (start: number, end: number, type: string) => void;
  maxHeight?: string;
  redact?: boolean;       // xem trước kiểu che kín [DA_CHE] thay vì mã theo loại [HO_TEN_1]
  showEye?: boolean;      // nút con mắt: xem trước văn bản sau khi che (mặc định có)
};

/** Đoạn thường, tách thêm các khoảng cần xem lại (chỉ phần chưa nằm trong thực thể). */
function plain(start: number, text: string, suspects: Suspect[]) {
  const cuts = new Set<number>([0, text.length]);
  for (const s of suspects) {
    for (const c of [s.start - start, s.end - start]) if (c > 0 && c < text.length) cuts.add(c);
  }
  const points = [...cuts].sort((a, b) => a - b);
  return points.slice(0, -1).map((from, i) => {
    const abs = start + from;
    const piece = text.slice(from, points[i + 1]);
    const hit = suspects.find((s) => s.start <= abs && abs < s.end);
    return hit ? (
      <span key={abs} data-start={abs} title="Cần xem lại, chưa che" className="rounded bg-amber-50 underline decoration-amber-600 decoration-dashed underline-offset-4">
        {piece}
      </span>
    ) : (
      <span key={abs} data-start={abs}>
        {piece}
      </span>
    );
  });
}

const conflict = (e: Entity) => e.flags?.includes("xung_dot") === true;

/** Ghi chú theo cờ của kiến trúc lai (chỉ để hiển thị). */
function flagNote(e: Entity): string {
  if (conflict(e)) return " – Đã che (hai nguồn không thống nhất), nên xem lại";
  if (e.flags?.includes("dong_thuan")) return " – Hai mô hình cùng thấy";
  return "";
}

/** Văn bản có tô sáng. Bấm vào chỗ tô để bỏ chọn/chọn lại; bôi đen một đoạn rồi bấm "Che đoạn này" để thêm chỗ bị sót. */
function Eye({ off }: { off: boolean }) {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
      <circle cx="12" cy="12" r="3" />
      {off && <path d="M3 3l18 18" />}
    </svg>
  );
}

export function Highlighted({ text, entities, suspects = [], excluded, onToggle, onAdd, maxHeight = "max-h-[60vh]", redact = false, showEye = true }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [sel, setSel] = useState<{ start: number; end: number } | null>(null);
  const [type, setType] = useState("HO_TEN");
  const [preview, setPreview] = useState(false); // false: tô sáng chỗ sẽ che; true: xem văn bản như sau khi che
  const labels = previewLabels(entities.filter((e) => !excluded?.has(keyOf(e))), redact);

  function offsetOf(node: Node, offset: number): number | null {
    const el = (node.nodeType === Node.TEXT_NODE ? node.parentElement : (node as Element))?.closest("[data-start]");
    if (!el || !box.current?.contains(el)) return null;
    const start = Number((el as HTMLElement).dataset.start);
    return node.nodeType === Node.TEXT_NODE ? start + offset : start;
  }

  function onMouseUp() {
    if (!onAdd) return;
    const s = window.getSelection();
    if (!s || s.isCollapsed || s.rangeCount === 0) return setSel(null);
    const r = s.getRangeAt(0);
    const a = offsetOf(r.startContainer, r.startOffset);
    const b = offsetOf(r.endContainer, r.endOffset);
    setSel(a !== null && b !== null && b > a ? { start: a, end: b } : null);
  }

  return (
    <div>
      {showEye && (
        <div className="mb-2 flex justify-end">
          <button
            type="button"
            aria-pressed={preview}
            onClick={() => { setPreview(!preview); setSel(null); window.getSelection()?.removeAllRanges(); }}
            title={preview ? "Đang xem như sau khi che. Bấm để hiện lại chỗ tô sáng" : "Bấm để xem văn bản như sau khi che"}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-sm ${preview ? "border-slate-800 bg-slate-800 text-white" : "border-slate-300 text-slate-700"}`}
          >
            <Eye off={preview} />
            {preview ? "Đang xem sau khi che" : "Xem sau khi che"}
          </button>
        </div>
      )}
      {onAdd && !preview && (
        <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
          <span className="text-slate-600">
            {sel ? `Đã bôi đen ${sel.end - sel.start} ký tự:` : "Hệ thống bỏ sót? Bôi đen đoạn cần che, chọn loại rồi bấm Che đoạn này."}
          </span>
          <select className="rounded border border-slate-300 px-2 py-1" value={type} onChange={(e) => setType(e.target.value)}>
            {MANUAL_TYPES.map((t) => (
              <option key={t} value={t}>
                {label(t)}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={!sel}
            className="rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40"
            onClick={() => {
              if (sel) onAdd(sel.start, sel.end, type);
              setSel(null);
              window.getSelection()?.removeAllRanges();
            }}
          >
            Che đoạn này
          </button>
        </div>
      )}
      <div
        ref={box}
        onMouseUp={onMouseUp}
        className={`${maxHeight} overflow-auto whitespace-pre-wrap break-words rounded-lg border border-slate-200 bg-white p-4 leading-7`}
      >
        {pieces(text, entities).map((p) => {
          if (!p.entity) return plain(p.start, p.text, suspects);
          const e = p.entity;
          const off = excluded?.has(keyOf(e));
          if (preview && !off) {
            return (
              <mark
                key={p.start}
                data-start={p.start}
                title={`${label(e.type)} – sẽ được che (xem trước, mã thực tế có thể khác). Bấm để bỏ chọn`}
                onClick={() => onToggle?.(e)}
                className="cursor-pointer rounded bg-slate-800 px-1 font-mono text-xs text-white"
              >
                {labels.get(keyOf(e))}
              </mark>
            );
          }
          return (
            <mark
              key={p.start}
              data-start={p.start}
              title={`${label(e.type)}${flagNote(e)}${off ? " (đã bỏ chọn, sẽ không che)" : ""} – bấm để ${off ? "chọn lại" : "bỏ chọn"}`}
              onClick={() => onToggle?.(e)}
              className={
                off
                  ? "cursor-pointer rounded bg-transparent px-0.5 text-slate-500 line-through decoration-slate-400"
                  : `cursor-pointer rounded px-0.5 ring-1 ${colorFor(e.type)}${conflict(e) ? " outline-2 outline-offset-2 outline-dashed outline-rose-600" : ""}`
              }
            >
              {p.text}
            </mark>
          );
        })}
      </div>
    </div>
  );
}
