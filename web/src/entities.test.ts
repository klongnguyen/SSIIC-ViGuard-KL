import { describe, expect, it } from "vitest";
import type { Entity } from "./api";
import { addManual, colorFor, pieces } from "./entities";

const TEXT = "Ông Nguyễn Văn An, SĐT 0912345678.";
const e = (start: number, end: number, type: string): Entity => ({
  start, end, type, text: TEXT.slice(start, end), score: 1, source: "regex",
});
const NAME = e(4, 17, "HO_TEN");
const PHONE = e(23, 33, "SDT");

describe("pieces", () => {
  it("cắt đủ văn bản, không mất ký tự", () => {
    const ps = pieces(TEXT, [PHONE, NAME]);
    expect(ps.map((p) => p.text).join("")).toBe(TEXT);
    expect(ps.filter((p) => p.entity).map((p) => p.text)).toEqual(["Nguyễn Văn An", "0912345678"]);
  });
  it("bỏ qua thực thể chồng lấn hoặc vượt độ dài", () => {
    expect(pieces(TEXT, [NAME, e(10, 20, "X"), { ...PHONE, end: 999 }]).filter((p) => p.entity)).toHaveLength(1);
  });
});

describe("addManual", () => {
  it("bỏ khoảng trắng hai đầu, nguồn là user", () => {
    const out = addManual(TEXT, [], 3, 17, "HO_TEN"); // bôi đen cả khoảng trắng phía trước
    expect(out).toEqual([{ start: 4, end: 17, type: "HO_TEN", text: "Nguyễn Văn An", score: 1, source: "user" }]);
  });
  it("vùng chọn chạm một phần thực thể thì nuốt trọn thực thể đó, không để lọt một phần", () => {
    const out = addManual(TEXT, [NAME, PHONE], 0, 8, "BI_MAT");
    expect(out.map((x) => [x.start, x.end, x.type])).toEqual([[0, 17, "BI_MAT"], [23, 33, "SDT"]]);
  });
  it("vùng chọn toàn khoảng trắng thì không đổi", () => {
    expect(addManual("a   b", [], 1, 4, "X")).toEqual([]);
  });
});

it("màu là lớp Tailwind cố định", () => {
  expect(colorFor("HO_TEN")).toMatch(/^bg-\w+-200 ring-\w+-\d00$/);
  expect(colorFor("MA_DU_AN")).toBe(colorFor("MA_DU_AN"));
});
