import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  activeRules,
  addRule,
  applyDraft,
  createDraft,
  deleteRule,
  discardDraft,
  getDraft,
  scanText,
  suggestLabelNames,
  suggestRegex,
  updateRule,
  type RegexSuggestion,
  type Draft,
  type Entity,
  type Rule,
  type RuleInput,
} from "../api";
import { Highlighted } from "./Highlighted";

type Form = {
  label_vi: string;
  label_en: string;
  rule_type: "model" | "regex";
  regex_pattern: string;
  examples: string;
  match_unaccented: boolean;
};
const EMPTY: Form = { label_vi: "", label_en: "", rule_type: "model", regex_pattern: "", examples: "", match_unaccented: true };

function toForm(r: Rule): Form {
  return {
    label_vi: r.label_vi,
    label_en: r.label_en ?? "",
    rule_type: r.rule_type,
    regex_pattern: r.regex_pattern ?? "",
    examples: r.examples.join("\n"),
    match_unaccented: r.match_unaccented,
  };
}

function toInput(f: Form): RuleInput {
  return {
    label_vi: f.label_vi.trim(),
    label_en: f.label_en.trim() || null,
    rule_type: f.rule_type,
    regex_pattern: f.rule_type === "regex" ? f.regex_pattern : null,
    // Nhập hàng loạt: mỗi dòng (hoặc mỗi dấu chấm phẩy) một ví dụ
    examples: f.examples.split(/[\n;]/).map((x) => x.trim()).filter(Boolean),
    match_unaccented: f.match_unaccented,
  };
}

function RuleTable({ rules, editable, onEdit, onToggle, onDelete }: {
  rules: Rule[];
  editable: boolean;
  onEdit?: (r: Rule) => void;
  onToggle?: (r: Rule) => void;
  onDelete?: (r: Rule) => void;
}) {
  if (rules.length === 0) return <p className="text-sm text-slate-600">Chưa có nhãn nào.</p>;
  return (
    <table className="w-full text-left text-sm">
      <thead className="text-slate-500">
        <tr>
          <th className="py-1">Nhãn</th>
          <th>Mã trong bản che</th>
          <th>Cách bắt</th>
          <th>Ví dụ</th>
          <th>Bật</th>
          {editable && <th />}
        </tr>
      </thead>
      <tbody>
        {rules.map((r) => (
          <tr key={r.rule_id} className="border-t border-slate-100 align-top">
            <td className="py-1.5">{r.label_vi}</td>
            <td><code>[{r.code}_1]</code></td>
            <td>
              {r.rule_type === "regex" ? <code className="break-all">{r.regex_pattern}</code> : "AI + ví dụ"}
              {r.examples.length > 0 && r.match_unaccented && <span className="block text-xs text-slate-500">khớp cả không dấu</span>}
            </td>
            <td>{r.examples.length}</td>
            <td>
              {editable ? <input type="checkbox" checked={r.is_enabled} onChange={() => onToggle?.(r)} /> : r.is_enabled ? "✓" : "–"}
            </td>
            {editable && (
              <td className="space-x-2 whitespace-nowrap text-right">
                <button type="button" className="text-teal-700 underline" onClick={() => onEdit?.(r)}>Sửa</button>
                <button type="button" className="text-rose-700 underline" onClick={() => onDelete?.(r)}>Xóa</button>
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** VL16: quản trị chính sách của phòng (D3 = c: bản nháp → quét thử → áp dụng). */
export function PolicyPage({ dept }: { dept: string }) {
  const [active, setActive] = useState<Rule[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const [editing, setEditing] = useState<Rule | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [trial, setTrial] = useState("");
  const [trialResult, setTrialResult] = useState<{ text: string; entities: Entity[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [nameHints, setNameHints] = useState<string[]>([]);
  const [negativeText, setNegativeText] = useState("");
  const [regexHint, setRegexHint] = useState<RegexSuggestion | null>(null);

  const load = useCallback(async () => {
    try {
      setActive(await activeRules(dept));
      setDraft(await getDraft(dept));
      setLoaded(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Không tải được chính sách");
    }
  }, [dept]);

  useEffect(() => {
    void load();
  }, [load]);

  // W3: gợi ý tên tiếng Anh cho AI khi đã nhập tên nhãn mà chưa có tên tiếng Anh
  useEffect(() => {
    const name = form.label_vi.trim();
    if (form.rule_type !== "model" || name.length < 2 || form.label_en.trim()) {
      setNameHints([]);
      return;
    }
    const timer = setTimeout(() => {
      suggestLabelNames(dept, name).then((c) => setNameHints(c.filter((x) => x.toLowerCase() !== name.toLowerCase())), () => setNameHints([]));
    }, 400);
    return () => clearTimeout(timer);
  }, [dept, form.label_vi, form.label_en, form.rule_type]);

  async function suggestPattern() {
    setError(null);
    const examples = form.examples.split(/[\n;]/).map((x) => x.trim()).filter(Boolean);
    try {
      setRegexHint(await suggestRegex(dept, examples, negativeText.trim() ? [negativeText] : []));
    } catch (e) {
      setRegexHint(null);
      setError(e instanceof ApiError ? e.message : "Không gợi ý được mẫu");
    }
  }

  async function act(job: () => Promise<unknown>, done?: string) {
    setError(null);
    setNotice(null);
    try {
      await job();
      await load();
      if (done) setNotice(done);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Có lỗi không mong muốn");
    }
  }

  async function save() {
    await act(async () => {
      const saved = editing ? await updateRule(dept, editing.rule_id, toInput(form)) : await addRule(dept, toInput(form));
      setWarnings(saved.warnings ?? []);
      setForm(EMPTY);
      setEditing(null);
    }, editing ? "Đã lưu nhãn vào bản nháp" : "Đã thêm nhãn vào bản nháp");
  }

  async function runTrial() {
    if (!draft) return;
    setError(null);
    try {
      setTrialResult(await scanText(trial, draft.policy_id));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Không quét thử được");
    }
  }

  if (!loaded) {
    return error ? <p className="rounded bg-rose-50 p-2 text-sm text-rose-800">{error}</p> : <p className="text-sm text-slate-600">Đang tải chính sách…</p>;
  }

  return (
    <div className="space-y-5">
      {error && <p className="rounded bg-rose-50 p-2 text-sm text-rose-800">{error}</p>}
      {notice && <p className="rounded bg-teal-50 p-2 text-sm text-teal-900">{notice}</p>}

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center">
          <h2 className="mr-auto text-lg font-semibold">Chính sách đang áp dụng cho nhân viên</h2>
          {!draft && (
            <button type="button" className="rounded-lg bg-teal-700 px-3 py-1.5 text-white" onClick={() => act(() => createDraft(dept))}>
              Sửa chính sách (tạo bản nháp)
            </button>
          )}
        </div>
        <RuleTable rules={active} editable={false} />
      </section>

      {draft && (
        <section className="rounded-xl border-2 border-amber-300 bg-white p-4 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <h2 className="mr-auto text-lg font-semibold">Bản nháp phiên bản {draft.version}</h2>
            <span className="text-sm text-slate-600">Nhân viên chưa bị ảnh hưởng tới khi bấm Áp dụng.</span>
            <button
              type="button"
              className="rounded-lg bg-teal-700 px-3 py-1.5 text-white"
              onClick={() => confirm("Áp dụng bản nháp cho toàn phòng từ lần quét kế tiếp?") && act(() => applyDraft(dept), "Đã áp dụng bản nháp")}
            >
              Áp dụng
            </button>
            <button
              type="button"
              className="rounded-lg border border-slate-300 px-3 py-1.5"
              onClick={() => confirm("Bỏ bản nháp? Mọi thay đổi chưa áp dụng sẽ mất.") && act(() => discardDraft(dept), "Đã bỏ bản nháp")}
            >
              Bỏ bản nháp
            </button>
          </div>
          <RuleTable
            rules={draft.rules}
            editable
            onEdit={(r) => {
              setEditing(r);
              setForm(toForm(r));
              setWarnings([]);
            }}
            onToggle={(r) => act(() => updateRule(dept, r.rule_id, { is_enabled: !r.is_enabled }))}
            onDelete={(r) => confirm(`Xóa nhãn "${r.label_vi}" khỏi bản nháp?`) && act(() => deleteRule(dept, r.rule_id))}
          />

          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <form
              className="space-y-2 text-sm"
              onSubmit={(e) => {
                e.preventDefault();
                void save();
              }}
            >
              <h3 className="font-semibold">{editing ? `Sửa nhãn ${editing.code}` : "Thêm nhãn bí mật"}</h3>
              <label className="block">
                Tên nhãn (thành mã trong bản che, nên đặt tên chung như "Mã dự án mật")
                <input required maxLength={200} className="mt-1 w-full rounded border border-slate-300 px-2 py-1"
                  value={form.label_vi} onChange={(e) => setForm({ ...form, label_vi: e.target.value })} />
              </label>
              <label className="block">
                Tên tiếng Anh cho AI (tùy chọn, ví dụ "project code")
                <input maxLength={200} className="mt-1 w-full rounded border border-slate-300 px-2 py-1"
                  value={form.label_en} onChange={(e) => setForm({ ...form, label_en: e.target.value })} />
              </label>
              {nameHints.length > 0 && (
                <p className="flex flex-wrap items-center gap-2 text-slate-700">
                  <span>Gợi ý tên tiếng Anh (AI thường hiểu tốt hơn):</span>
                  {nameHints.map((h) => (
                    <button key={h} type="button" className="rounded-full border border-teal-300 bg-teal-50 px-2 py-0.5 text-teal-900"
                      onClick={() => setForm({ ...form, label_en: h })}>
                      {h}
                    </button>
                  ))}
                </p>
              )}
              <div className="flex gap-4">
                <label className="flex items-center gap-1">
                  <input type="radio" checked={form.rule_type === "model"} onChange={() => setForm({ ...form, rule_type: "model" })} />
                  AI nhận diện theo tên nhãn
                </label>
                <label className="flex items-center gap-1">
                  <input type="radio" checked={form.rule_type === "regex"} onChange={() => setForm({ ...form, rule_type: "regex" })} />
                  Theo mẫu (regex)
                </label>
              </div>
              {form.rule_type === "regex" && (
                <label className="block">
                  Mẫu regex (cú pháp RE2, ví dụ <code>PH-\d{"{4}"}-\d{"{3}"}</code>)
                  <input required maxLength={500} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 font-mono"
                    value={form.regex_pattern} onChange={(e) => setForm({ ...form, regex_pattern: e.target.value })} />
                </label>
              )}
              {form.rule_type === "regex" && (
                <div className="space-y-2 rounded border border-slate-200 bg-slate-50 p-2">
                  <p>Chưa biết viết regex? Nhập vài giá trị thật vào ô Ví dụ bên dưới rồi bấm gợi ý.</p>
                  <label className="block">
                    Tài liệu mẫu không có bí mật (không bắt buộc, để biết mẫu bắt nhầm gì)
                    <textarea rows={2} className="mt-1 w-full rounded border border-slate-300 px-2 py-1"
                      value={negativeText} onChange={(e) => setNegativeText(e.target.value)} />
                  </label>
                  <button type="button" disabled={!form.examples.trim()} onClick={() => void suggestPattern()}
                    className="rounded-lg border border-slate-400 px-3 py-1 disabled:opacity-40">
                    Gợi ý mẫu từ ví dụ
                  </button>
                  {regexHint && (
                    <div className="space-y-1">
                      <p>Mẫu gợi ý (từ {regexHint.examples} ví dụ): <code className="break-all font-mono">{regexHint.pattern}</code></p>
                      {regexHint.negative_count > 0 && (
                        <p className="text-amber-900">Bắt {regexHint.negative_count} chỗ trong tài liệu không có bí mật: {regexHint.negative_matches.join(", ")}</p>
                      )}
                      {regexHint.warnings.map((w) => <p key={w} className="text-amber-900">⚠ {w}</p>)}
                      <button type="button" className="rounded-lg bg-teal-700 px-3 py-1 text-white"
                        onClick={() => setForm({ ...form, regex_pattern: regexHint.pattern })}>
                        Dùng mẫu này
                      </button>
                    </div>
                  )}
                </div>
              )}
              <label className="block">
                Ví dụ: luôn bị che (mỗi dòng một giá trị, dán được cả danh sách, tối đa 2000)
                <textarea rows={5} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 font-mono"
                  value={form.examples} onChange={(e) => setForm({ ...form, examples: e.target.value })} />
              </label>
              <label className="flex items-center gap-1">
                <input type="checkbox" checked={form.match_unaccented}
                  onChange={(e) => setForm({ ...form, match_unaccented: e.target.checked })} />
                Khớp cả khi viết không dấu (nhập "Phượng Hoàng" thì che cả "phuong hoang")
              </label>
              <div className="flex gap-2">
                <button type="submit" className="rounded-lg bg-slate-800 px-3 py-1.5 text-white">
                  {editing ? "Lưu" : "Thêm vào bản nháp"}
                </button>
                {editing && (
                  <button type="button" className="rounded-lg border border-slate-300 px-3 py-1.5"
                    onClick={() => { setEditing(null); setForm(EMPTY); }}>
                    Hủy
                  </button>
                )}
              </div>
              {warnings.map((w) => (
                <p key={w} className="rounded bg-amber-50 p-2 text-amber-900">⚠ {w}</p>
              ))}
            </form>

            <div className="space-y-2 text-sm">
              <h3 className="font-semibold">Quét thử bản nháp</h3>
              <textarea rows={5} className="w-full rounded border border-slate-300 px-2 py-1"
                placeholder="Dán một đoạn văn bản mẫu để xem bản nháp bắt được gì"
                value={trial} onChange={(e) => setTrial(e.target.value)} />
              <button type="button" disabled={!trial.trim()} onClick={runTrial}
                className="rounded-lg bg-slate-800 px-3 py-1.5 text-white disabled:opacity-40">
                Quét thử
              </button>
              {trialResult && <Highlighted text={trialResult.text} entities={trialResult.entities} maxHeight="max-h-64" />}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
