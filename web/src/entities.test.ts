import { describe, expect, it } from "vitest";
import type { Entity } from "./api";
import { addManual, colorFor, pieces, previewLabels } from "./entities";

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
  it("chấp nhận chỗ cần xem lại mới che một phần (nguồn gliner) thì nuốt trọn thực thể đã che, thành một chỗ liền", () => {
    const partial = e(8, 22, "HO_TEN"); // chồng lên cuối NAME (4..17) và chạm chữ SĐT
    const out = addManual(TEXT, [{ ...NAME, flags: ["dong_thuan"] }, PHONE], partial.start, partial.end, partial.type);
    expect(out.map((x) => [x.start, x.end, x.type, x.source])).toEqual([[4, 22, "HO_TEN", "user"], [23, 33, "SDT", "regex"]]);
  });
  it("vùng chọn toàn khoảng trắng thì không đổi", () => {
    expect(addManual("a   b", [], 1, 4, "X")).toEqual([]);
  });
});

it("nhãn xem trước đánh số theo thứ tự, cùng giá trị cùng mã, che kín thì một mã chung", () => {
  const a = e(0, 3, "HO_TEN"), b = e(10, 13, "HO_TEN"), c = e(20, 23, "HO_TEN");
  const same = { ...c, text: a.text }; // trùng giá trị với a
  const labels = previewLabels([c, a, b].map((x) => (x === c ? same : x)), false);
  expect([a, b, same].map((x) => labels.get(`${x.start}-${x.end}`))).toEqual(["[HO_TEN_1]", "[HO_TEN_2]", "[HO_TEN_1]"]);
  expect([...previewLabels([a, b], true).values()]).toEqual(["[DA_CHE]", "[DA_CHE]"]);
});

it("màu là lớp Tailwind cố định", () => {
  expect(colorFor("HO_TEN")).toMatch(/^bg-\w+-200 ring-\w+-\d00$/);
  expect(colorFor("MA_DU_AN")).toBe(colorFor("MA_DU_AN"));
});
