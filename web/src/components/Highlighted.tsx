import { useRef, useState } from "react";
import type { Entity, Suspect } from "../api";
import { MANUAL_TYPES, colorFor, keyOf, label, pieces } from "../entities";

type Props = {
  text: string;
  entities: Entity[];
  suspects?: Suspect[];   // lớp 2: gạch chân nét đứt phần chưa che, không đổi gì ở danh sách che
  excluded?: Set<string>;
  onToggle?: (e: Entity) => void;
  onAdd?: (start: number, end: number, type: string) => void;
  maxHeight?: string;
};

/** Đoạn thường, tách thêm các khoảng lớp 2 nghi ngờ (chỉ phần chưa nằm trong thực thể). */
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
      <span key={abs} data-start={abs} title="Lớp 2 nghi ngờ, chưa che" className="rounded bg-amber-50 underline decoration-amber-600 decoration-dashed underline-offset-4">
        {piece}
      </span>
    ) : (
      <span key={abs} data-start={abs}>
        {piece}
      </span>
    );
  });
}

/** Văn bản có tô sáng. Bấm vào chỗ tô để bỏ chọn/chọn lại; bôi đen một đoạn rồi bấm "Che đoạn này" để thêm chỗ bị sót. */
export function Highlighted({ text, entities, suspects = [], excluded, onToggle, onAdd, maxHeight = "max-h-[60vh]" }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [sel, setSel] = useState<{ start: number; end: number } | null>(null);
  const [type, setType] = useState("HO_TEN");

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
      {onAdd && (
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
          return (
            <mark
              key={p.start}
              data-start={p.start}
              title={`${label(e.type)}${off ? " (đã bỏ chọn, sẽ không che)" : ""} – bấm để ${off ? "chọn lại" : "bỏ chọn"}`}
              onClick={() => onToggle?.(e)}
              className={
                off
                  ? "cursor-pointer rounded bg-transparent px-0.5 text-slate-500 line-through decoration-slate-400"
                  : `cursor-pointer rounded px-0.5 ring-1 ${colorFor(e.type)}`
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
