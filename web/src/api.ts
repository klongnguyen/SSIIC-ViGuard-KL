// Gọi API theo docs/openapi.yaml.
// Vé đăng nhập chỉ giữ trong bộ nhớ (biến module), không lưu localStorage/sessionStorage/cookie:
// đóng hoặc tải lại trang là đăng xuất, mã độc đọc ổ đĩa không lấy được vé.

export type Entity = {
  start: number;
  end: number;
  type: string;
  text: string;
  score: number;
  source: "regex" | "gliner" | "ner" | "dictionary" | "user" | "openmed";
  // Kiến trúc lai: dong_thuan = hai mô hình cùng thấy; xung_dot = hai nguồn không thống nhất (đã che, nên xem lại). Chỉ để hiển thị.
  flags?: string[];
};

export type User = { id: string; username: string; role: string; dept_id: string | null };
export type Session = { token: string; user: User; expiresAt: number };
// Chỗ cần xem lại (có khi bật kiến trúc lai hoặc bộ dò thứ hai): còn sót hoặc mới che một phần; chưa che, người duyệt quyết định
export type Suspect = { start: number; end: number; type: string; text: string; score: number; reason: "sot" | "che_mot_phan"; covered: number; source?: "gliner" | "openmed" };
export type ScanResult = { text: string; entities: Entity[]; suspects?: Suspect[]; warnings?: string[] };
// kind/source/label chỉ có ở vùng do hệ thống đề xuất (S2: "signature"); máy chủ chỉ dùng page và box khi xuất
export type Region = { page: number; box: [number, number, number, number]; kind?: string; source?: string; label?: string };
export type FileUnit = { start: number; end: number; text: string; page: number | null; box: Region["box"] | null; location: string | null };
export type FileScanResult = ScanResult & {
  file_type: "docx" | "pdf" | "png" | "jpeg" | "xlsx";
  scan_id: string | null;
  can_export: boolean;
  units: FileUnit[];
  pages: { width: number; height: number; blocked: boolean; ocr_limited?: boolean }[];
  suggested_regions?: Region[];
};
export type Mode = "reversible" | "redact";

export type Rule = {
  rule_id: string;
  policy_id: string;
  code: string;
  label_vi: string;
  label_en: string | null;
  rule_type: "model" | "regex";
  regex_pattern: string | null;
  threshold: number | null;
  examples: string[];
  match_unaccented: boolean;
  action_mode: string;
  is_enabled: boolean;
  warnings?: string[];
};
export type RuleInput = Partial<Omit<Rule, "rule_id" | "policy_id" | "code" | "warnings">> & { code?: string };
export type Draft = { policy_id: string; version: number; rules: Rule[] };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let token: string | null = null;
let onExpired: () => void = () => {};

export function setAuth(t: string | null, expired: () => void = () => {}) {
  token = t;
  onExpired = expired;
}

function message(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (status === 422) return "Dữ liệu gửi lên không hợp lệ";
  if (status === 413) return "Tệp quá lớn";
  if (status === 429) return "Thử sai quá nhiều lần, hãy chờ rồi thử lại";
  if (status >= 500) return "Máy chủ gặp lỗi, hãy thử lại";
  return `Lỗi ${status}`;
}

async function call(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers, cache: "no-store", credentials: "omit" });
  } catch {
    throw new ApiError(0, "Không kết nối được máy chủ ViGuard");
  }
  if (res.status === 401 && token) {
    onExpired();
    throw new ApiError(401, "Phiên đăng nhập đã hết hạn, hãy đăng nhập lại");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, message(res.status, body));
  }
  return res;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export async function login(username: string, password: string): Promise<Session> {
  const body = new URLSearchParams({ username, password });
  const res = await call("/api/auth/login", { method: "POST", body });
  const data = (await res.json()) as { access_token: string; expires_in: number; user: User };
  return { token: data.access_token, user: data.user, expiresAt: Date.now() + data.expires_in * 1000 };
}

export async function scanText(text: string, policyId?: string): Promise<ScanResult> {
  return (await call("/api/scan", json({ text, policy_id: policyId ?? null }))).json();
}

export async function anonymizeText(text: string, entities: Entity[], mode: Mode): Promise<string> {
  const res = await call("/api/anonymize", json({ text, entities, mode }));
  return ((await res.json()) as { text: string }).text;
}

function fileForm(file: File, fields: Record<string, string>): FormData {
  const form = new FormData();
  form.append("file", file);
  for (const [k, v] of Object.entries(fields)) form.append(k, v);
  return form;
}

export async function scanFile(file: File): Promise<FileScanResult> {
  return (await call("/api/files/scan", { method: "POST", body: fileForm(file, {}) })).json();
}

export async function previewPage(scanId: string, page: number): Promise<Blob> {
  return (await call(`/api/files/preview/${encodeURIComponent(scanId)}/${page}`)).blob();
}

export async function releasePreview(scanId: string): Promise<void> {
  await call(`/api/files/preview/${encodeURIComponent(scanId)}`, { method: "DELETE" });
}

export type MaskedFile = { blob: Blob; count: number; warnings: string[]; ext: "docx" | "pdf" };

export async function maskFile(file: File, entities: Entity[], mode: Mode,
  review?: { scanId: string; regions: Region[]; reviewedPages: number[] }): Promise<MaskedFile> {
  const res = await call("/api/files", {
    method: "POST",
    body: fileForm(file, { mode, entities: JSON.stringify(entities), ...(review ? {
      scan_id: review.scanId, regions: JSON.stringify(review.regions), reviewed_pages: JSON.stringify(review.reviewedPages),
    } : {}) }),
  });
  let warnings: string[] = [];
  try {
    warnings = JSON.parse(decodeURIComponent(res.headers.get("X-ViGuard-Canh-Bao") ?? "[]"));
  } catch {
    warnings = [];
  }
  return { blob: await res.blob(), count: Number(res.headers.get("X-ViGuard-So-Thuc-The") ?? 0), warnings,
    ext: res.headers.get("Content-Type")?.startsWith("application/pdf") ? "pdf" : "docx" };
}

// --- Chính sách (VL13, D3 = c: sửa trên bản nháp, quét thử, áp dụng) ---

const base = (dept: string) => `/api/policies/${encodeURIComponent(dept)}`;

export async function activeRules(dept: string): Promise<Rule[]> {
  return (await call(`${base(dept)}/rules`)).json();
}

export async function getDraft(dept: string): Promise<Draft | null> {
  try {
    return await (await call(`${base(dept)}/draft`)).json();
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}

export async function createDraft(dept: string): Promise<Draft> {
  return (await call(`${base(dept)}/draft`, { method: "POST" })).json();
}

/** W3: gợi ý nhanh các cách đặt tên nhãn cho AI (không chạy mô hình). */
export async function suggestLabelNames(dept: string, name: string): Promise<string[]> {
  const res = await call(`${base(dept)}/draft/label-names?name=${encodeURIComponent(name)}`);
  return ((await res.json()) as { candidates: string[] }).candidates;
}

export type RegexSuggestion = {
  pattern: string; shapes: number; examples: number; negative_count: number; negative_matches: string[]; warnings: string[];
};

/** P1: sinh mẫu regex từ ví dụ, kèm các chỗ mẫu bắt nhầm trên tài liệu không có bí mật. */
export async function suggestRegex(dept: string, examples: string[], negatives: string[] = []): Promise<RegexSuggestion> {
  return (await call(`${base(dept)}/draft/suggest-regex`, json({ examples, negatives }))).json();
}

export async function addRule(dept: string, rule: RuleInput): Promise<Rule> {
  return (await call(`${base(dept)}/draft/rules`, json(rule))).json();
}

export async function updateRule(dept: string, id: string, changes: RuleInput): Promise<Rule> {
  const init = json(changes);
  return (await call(`${base(dept)}/draft/rules/${encodeURIComponent(id)}`, { ...init, method: "PATCH" })).json();
}

export async function deleteRule(dept: string, id: string): Promise<void> {
  await call(`${base(dept)}/draft/rules/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function applyDraft(dept: string): Promise<{ policy_id: string; version: number }> {
  return (await call(`${base(dept)}/draft/apply`, { method: "POST" })).json();
}

export async function discardDraft(dept: string): Promise<void> {
  await call(`${base(dept)}/draft`, { method: "DELETE" });
}
