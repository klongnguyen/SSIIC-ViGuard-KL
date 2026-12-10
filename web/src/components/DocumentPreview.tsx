import { useEffect, useRef, useState } from "react";
import { previewPage, type Entity, type FileScanResult, type Region } from "../api";

type Props = {
  scan: FileScanResult; chosen: Entity[]; regions: Region[]; reviewed: Set<number>;
  onRegions: (regions: Region[]) => void; onReviewed: (pages: Set<number>) => void;
};

export function DocumentPreview({ scan, chosen, regions, reviewed, onRegions, onReviewed }: Props) {
  const [page, setPage] = useState(0);
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState<Region["box"] | null>(null);
  const start = useRef<[number, number] | null>(null);
  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    setUrl(null); setError("");
    previewPage(scan.scan_id!, page).then((blob) => {
      if (!active) return;
      objectUrl = URL.createObjectURL(blob); setUrl(objectUrl);
    }).catch(() => { if (active) setError("Không tải được trang; phiên hết hạn sau 5 phút, hãy quét lại."); });
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [scan.scan_id, page]);
  const automatic = scan.units.filter((u) => u.page === page && u.box && chosen.some((e) => u.start < e.end && e.start < u.end));
  function point(event: React.PointerEvent<SVGSVGElement>): [number, number] {
    const r = event.currentTarget.getBoundingClientRect();
    return [Math.max(0, Math.min(1, (event.clientX - r.left) / r.width)),
      Math.max(0, Math.min(1, (event.clientY - r.top) / r.height))];
  }
  function box(a: [number, number], b: [number, number]): Region["box"] {
    return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
  }
  const button = "rounded border border-slate-300 px-3 py-1 disabled:opacity-40";
  return <div className="mb-4 space-y-2 rounded-lg border border-slate-300 p-3">
    <div className="flex flex-wrap items-center gap-3">
      <button type="button" className={button} disabled={page === 0} onClick={() => setPage(page - 1)}>Trang trước</button>
      <span>Trang {page + 1}/{scan.pages.length}</span>
      <button type="button" className={button} disabled={page + 1 === scan.pages.length} onClick={() => setPage(page + 1)}>Trang sau</button>
      <button type="button" className={button} onClick={() => onRegions([...regions.filter((r) => r.page !== page), { page, box: [0, 0, 1, 1] }])}>Che kín cả trang</button>
    </div>
    <p className="text-sm text-slate-600">Kéo trên ảnh để thêm vùng che. Vùng đỏ là nội dung được chọn; hệ thống che cả dòng chứa PII. Vùng xanh là chữ ký do hệ thống đề xuất: bỏ vùng nếu không phải chữ ký, vẽ thêm nếu còn sót.</p>
    {scan.pages[page].blocked && <p className="rounded bg-amber-50 p-2 text-sm text-amber-900">Trang chưa đọc đầy đủ. Chỉ có thể xuất khi chọn che kín cả trang hoặc quét lại sau khi cấu hình OCR.</p>}
    {scan.pages[page].ocr_limited && <p className="rounded bg-amber-50 p-2 text-sm text-amber-900">OCR chưa đọc đủ dấu tiếng Việt. Hãy đọc ảnh gốc và vẽ thêm vùng che, đặc biệt với họ tên/địa chỉ. Điểm OCR cao không bảo đảm nội dung đã được đọc đúng.</p>}
    {error && <p className="text-rose-800">{error}</p>}
    {url && <div className="relative mx-auto max-w-3xl select-none">
      <img src={url} alt={`Bản gốc trang ${page + 1}, chỉ hiện trong phiên này`} className="block w-full" draggable={false} />
      <svg className="absolute inset-0 h-full w-full cursor-crosshair touch-none" viewBox="0 0 1 1" preserveAspectRatio="none"
        aria-label="Vẽ vùng cần che"
        onPointerDown={(e) => { start.current = point(e); e.currentTarget.setPointerCapture(e.pointerId); }}
        onPointerMove={(e) => { if (start.current) setDrag(box(start.current, point(e))); }}
        onPointerCancel={() => { start.current = null; setDrag(null); }}
        onPointerUp={(e) => {
          if (start.current) {
            const b = box(start.current, point(e));
            if (b[2] - b[0] > 0.002 && b[3] - b[1] > 0.002) onRegions([...regions, { page, box: b }]);
          }
          start.current = null; setDrag(null);
        }}>
        {[...automatic.map((u) => ({ box: u.box!, signature: false })),
          ...regions.filter((r) => r.page === page).map((r) => ({ box: r.box, signature: r.kind === "signature" })),
          ...(drag ? [{ box: drag, signature: false }] : [])]
          .map(({ box: [x0, y0, x1, y1], signature }, i) => <rect key={i} x={x0} y={y0} width={x1 - x0} height={y1 - y0}
            fill={signature ? "rgba(37,99,235,.35)" : "rgba(225,29,72,.35)"} stroke={signature ? "#1d4ed8" : "#be123c"} strokeWidth="0.002" />)}
      </svg>
    </div>}
    <div className="flex flex-wrap gap-2">{regions.map((r, i) => r.page === page && <button key={i} type="button" className={button}
      onClick={() => onRegions(regions.filter((_, n) => n !== i))}>{r.kind === "signature" ? `Bỏ vùng chữ ký đề xuất ${i + 1}` : `Bỏ vùng tự chọn ${i + 1}`}</button>)}</div>
    <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={reviewed.has(page)} disabled={!url}
      onChange={(e) => { const next = new Set(reviewed); if (e.target.checked) next.add(page); else next.delete(page); onReviewed(next); }} />
      Tôi đã đọc ảnh gốc, kiểm tra vùng che và tự bổ sung chỗ OCR bỏ sót ({reviewed.size}/{scan.pages.length} trang đã duyệt).
    </label>
  </div>;
}
