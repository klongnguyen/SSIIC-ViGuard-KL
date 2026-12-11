import type { Entity } from "./api";

export const TYPE_LABELS: Record<string, string> = {
  HO_TEN: "Họ tên",
  TO_CHUC: "Tổ chức",
  DIA_CHI: "Địa chỉ",
  CCCD: "CCCD",
  CMND: "CMND",
  SDT: "Số điện thoại",
  EMAIL: "Email",
  MST: "Mã số thuế",
  STK: "Số tài khoản",
  SO_THE: "Số thẻ",
  HO_CHIEU: "Số hộ chiếu",
  BHXH: "Mã số BHXH",
  BHYT: "Số thẻ BHYT",
  NGAY_SINH: "Ngày sinh",
  DINH_DANH: "Số định danh",
};

// Loại người dùng chọn khi tự đánh dấu chỗ hệ thống bỏ sót
export const MANUAL_TYPES = ["HO_TEN", "TO_CHUC", "DIA_CHI", "SDT", "EMAIL", "CCCD", "STK", "MST", "HO_CHIEU", "BHXH", "BHYT", "BI_MAT"];
TYPE_LABELS.BI_MAT = "Thông tin mật khác";

export const label = (type: string) => TYPE_LABELS[type] ?? type;

// Lớp Tailwind phải là chuỗi cố định để Tailwind sinh CSS
const PALETTE = [
  "bg-amber-200 ring-amber-400",
  "bg-sky-200 ring-sky-400",
  "bg-rose-200 ring-rose-400",
  "bg-emerald-200 ring-emerald-400",
  "bg-violet-200 ring-violet-400",
  "bg-orange-200 ring-orange-400",
  "bg-lime-200 ring-lime-500",
  "bg-fuchsia-200 ring-fuchsia-400",
  "bg-cyan-200 ring-cyan-400",
  "bg-yellow-200 ring-yellow-500",
];
const FIXED: Record<string, number> = { HO_TEN: 0, SDT: 1, EMAIL: 2, DIA_CHI: 3, TO_CHUC: 4, CCCD: 5, STK: 6, MST: 7 };

export function colorFor(type: string): string {
  if (type in FIXED) return PALETTE[FIXED[type]];
  let h = 0;
  for (const c of type) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

export const keyOf = (e: Pick<Entity, "start" | "end">) => `${e.start}-${e.end}`;

/** Nhãn xem trước khi che, theo thứ tự xuất hiện: `[HO_TEN_1]` (cùng giá trị thì cùng mã), hoặc `[DA_CHE]` khi che kín. Chỉ để hiển thị. */
export function previewLabels(entities: Entity[], redact: boolean): Map<string, string> {
  const out = new Map<string, string>();
  const seen = new Map<string, string>();
  const counter: Record<string, number> = {};
  for (const e of [...entities].sort((a, b) => a.start - b.start)) {
    if (redact) { out.set(keyOf(e), "[DA_CHE]"); continue; }
    const same = `${e.type}|${e.text.trim().toLowerCase()}`;
    let code = seen.get(same);
    if (!code) {
      counter[e.type] = (counter[e.type] ?? 0) + 1;
      code = `[${e.type}_${counter[e.type]}]`;
      seen.set(same, code);
    }
    out.set(keyOf(e), code);
  }
  return out;
}

export type Piece = { start: number; text: string; entity: Entity | null };

/** Cắt văn bản thành các đoạn thường và đoạn thực thể (thực thể đã sắp, không chồng lấn). */
export function pieces(text: string, entities: Entity[]): Piece[] {
  const out: Piece[] = [];
  let cursor = 0;
  for (const e of [...entities].sort((a, b) => a.start - b.start)) {
    if (e.start < cursor || e.end > text.length) continue;
    if (e.start > cursor) out.push({ start: cursor, text: text.slice(cursor, e.start), entity: null });
    out.push({ start: e.start, text: text.slice(e.start, e.end), entity: e });
    cursor = e.end;
  }
  if (cursor < text.length) out.push({ start: cursor, text: text.slice(cursor), entity: null });
  return out;
}

/** Thêm vùng người dùng tự đánh dấu: bỏ khoảng trắng hai đầu, thay các thực thể chồng lấn với vùng này. */
export function addManual(text: string, entities: Entity[], start: number, end: number, type: string): Entity[] {
  while (start < end && /\s/.test(text[start])) start++;
  while (end > start && /\s/.test(text[end - 1])) end--;
  if (end <= start) return entities;
  for (const e of entities) {
    if (e.start < end && start < e.end) {
      start = Math.min(start, e.start); // nuốt trọn thực thể chồng lấn để không để lọt một phần
      end = Math.max(end, e.end);
    }
  }
  const kept = entities.filter((e) => e.end <= start || e.start >= end);
  const added: Entity = { start, end, type, text: text.slice(start, end), score: 1, source: "user" };
  return [...kept, added].sort((a, b) => a.start - b.start);
}
