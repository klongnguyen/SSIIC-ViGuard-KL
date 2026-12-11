import type { Entity } from "../api";
import { colorFor, keyOf, label } from "../entities";

const SOURCE: Record<string, string> = {
  regex: "mẫu",
  gliner: "AI",
  ner: "AI",
  openmed: "AI",
  dictionary: "từ khóa",
  user: "bạn thêm",
};

/** Gộp các lần xuất hiện của cùng một giá trị (bỏ qua khác biệt khoảng trắng, hoa thường). */
function byValue(list: Entity[]): [string, Entity[]][] {
  const m = new Map<string, Entity[]>();
  for (const e of list) {
    const k = e.text.split(/\s+/).join(" ").toLowerCase();
    m.set(k, [...(m.get(k) ?? []), e]);
  }
  return [...m.values()].map((items) => [items[0].text, items]);
}

type Props = { entities: Entity[]; excluded: Set<string>; onChange: (excluded: Set<string>) => void; scanOnly?: boolean };

/** Danh sách thực thể theo loại, có ô chọn: bỏ chọn chỗ bắt nhầm trước khi xuất (VL11). */
export function EntityList({ entities, excluded, onChange, scanOnly = false }: Props) {
  const groups = new Map<string, Entity[]>();
  for (const e of entities) groups.set(e.type, [...(groups.get(e.type) ?? []), e]);
  const chosen = entities.filter((e) => !excluded.has(keyOf(e))).length;

  function toggle(keys: string[], off: boolean) {
    const next = new Set(excluded);
    for (const k of keys) {
      if (off) next.add(k);
      else next.delete(k);
    }
    onChange(next);
  }

  if (entities.length === 0) {
    return <p className="text-sm text-slate-600">{scanOnly ? "Không phát hiện PII trong phạm vi đã quét." : "Không phát hiện thông tin cần che. Bạn vẫn có thể bôi đen để tự đánh dấu."}</p>;
  }
  return (
    <div className="space-y-3 text-sm">
      <p className="font-medium">
        {scanOnly ? "Đang xem" : "Sẽ che"} {chosen}/{entities.length} chỗ
      </p>
      {[...groups.entries()].map(([type, list]) => {
        const keys = list.map(keyOf);
        const allOff = keys.every((k) => excluded.has(k));
        return (
          <div key={type} className="rounded-lg border border-slate-200 bg-white">
            <label className="flex cursor-pointer items-center gap-2 border-b border-slate-100 px-3 py-2">
              <input type="checkbox" checked={!allOff} onChange={() => toggle(keys, !allOff)} />
              <span className={`rounded px-1.5 ring-1 ${colorFor(type)}`}>{label(type)}</span>
              <span className="text-slate-500">({list.length})</span>
            </label>
            <ul className="max-h-48 overflow-auto px-3 py-1">
              {byValue(list).map(([value, items]) => {
                const ks = items.map(keyOf);
                const off = ks.every((k) => excluded.has(k));
                return (
                  <li key={ks[0]}>
                    <label className="flex cursor-pointer items-start gap-2 py-0.5">
                      <input type="checkbox" className="mt-1" checked={!off} onChange={() => toggle(ks, !off)} />
                      <span className={off ? "text-slate-400 line-through" : ""}>{value}</span>
                      {items.length > 1 && <span className="text-xs text-slate-500">×{items.length}</span>}
                      <span className="ml-auto shrink-0 text-xs text-slate-400">{SOURCE[items[0].source] ?? items[0].source}</span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </div>
  );
}
