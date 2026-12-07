// Chạy hết kịch bản demo trên trình duyệt thật (Edge hoặc Chrome có sẵn trên máy), chụp ảnh từng bước.
// Dùng để tổng duyệt (VL21) và lấy ảnh cho hồ sơ. Dữ liệu trong kịch bản là giả.
//
//   VG_URL=http://127.0.0.1:8080 VG_ADMIN=quantri VG_ADMIN_PASS=... VG_STAFF=nhanvien VG_STAFF_PASS=... \
//   VG_DOCX=duong/dan/tep.docx VG_OUT=thu-muc-anh node e2e/demo.mjs
//
// Mật khẩu chỉ lấy từ biến môi trường, không ghi trong repo.
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright-core";

const env = (k, d) => process.env[k] ?? d ?? (() => { throw new Error(`Thiếu biến ${k}`); })();
const URL = env("VG_URL", "http://127.0.0.1:8080");
const OUT = env("VG_OUT", "e2e-anh");
mkdirSync(OUT, { recursive: true });

export const SAMPLE = [
  "HỢP ĐỒNG DỊCH VỤ số 12/2026/HĐDV",
  "Bên A: Công ty TNHH Thương mại Sao Việt, mã số thuế 0310567896, địa chỉ 140 Lê Trọng Tấn, phường Tây Thạnh, TP. Hồ Chí Minh.",
  "Đại diện: ông Nguyễn Văn An, CCCD 079203001234, SĐT 0912 345 678, email an.nguyen@saoviet.vn.",
  "Bên B: bà Trần Thị Bình, số tài khoản 0071000123456 tại Vietcombank.",
  "Hai bên thống nhất triển khai dự án Phượng Hoàng trong quý 1/2027.",
].join("\n");

const problems = [];
const shot = async (page, name) => page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });

async function login(page, user, pass) {
  await page.goto(URL);
  await page.getByLabel("Tên đăng nhập").fill(user);
  await page.getByLabel("Mật khẩu").fill(pass);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await page.getByRole("button", { name: "Đăng xuất" }).waitFor();
}

async function logout(page) {
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await page.getByLabel("Tên đăng nhập").waitFor();
}

const browser = await chromium.launch({ channel: process.env.VG_BROWSER ?? "msedge", headless: true });
const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, acceptDownloads: true, locale: "vi-VN" });
await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: URL });
const page = await context.newPage();
// Trình duyệt ghi mọi phản hồi 4xx vào console; kiểm tra phản hồi trực tiếp thay vì đọc console
page.on("console", (m) => m.type() === "error" && !m.text().startsWith("Failed to load resource") && problems.push(`console: ${m.text()}`));
page.on("response", (r) => {
  const draftMissing = r.status() === 404 && r.request().method() === "GET" && r.url().endsWith("/draft");
  if (r.status() >= 400 && !draftMissing) problems.push(`HTTP ${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`);
});
page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));

try {
  // 1. Đăng nhập (quản trị viên chính sách)
  await page.goto(URL);
  await shot(page, "01-dang-nhap");
  await login(page, env("VG_ADMIN"), env("VG_ADMIN_PASS"));

  // 2. Quản trị chính sách: bản nháp → thêm nhãn → quét thử → áp dụng (D3 = c)
  await page.getByRole("button", { name: "Chính sách phòng" }).click();
  await page.getByText("Chính sách đang áp dụng cho nhân viên").waitFor();
  const create = page.getByRole("button", { name: "Sửa chính sách (tạo bản nháp)" });
  if (await create.isVisible()) await create.click();
  await page.getByText(/Bản nháp phiên bản/).waitFor();
  if ((await page.locator("section.border-amber-300").getByRole("cell", { name: "Tên dự án mật" }).count()) === 0) {
    await page.getByLabel(/^Tên nhãn/).fill("Tên dự án mật");
    await page.getByLabel(/^Ví dụ/).fill("Phượng Hoàng\nBạch Long");
    await page.getByRole("button", { name: "Thêm vào bản nháp" }).click();
    await page.getByText("Đã thêm nhãn vào bản nháp").waitFor();
  }
  await page.getByPlaceholder(/Dán một đoạn văn bản mẫu/).fill("Kế hoạch du an phuong hoang giao cho ông Nguyễn Văn An.");
  await page.getByRole("button", { name: "Quét thử" }).click();
  await page.locator("mark", { hasText: "phuong hoang" }).waitFor();
  await shot(page, "02-chinh-sach-ban-nhap-quet-thu");
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Áp dụng" }).click();
  await page.getByText("Đã áp dụng bản nháp").waitFor();
  await shot(page, "03-chinh-sach-da-ap-dung");
  await logout(page);

  // 3. Nhân viên che văn bản dán vào
  await login(page, env("VG_STAFF"), env("VG_STAFF_PASS"));
  await page.getByPlaceholder(/Dán nội dung/).fill(SAMPLE);
  await page.getByRole("button", { name: "Quét thông tin nhạy cảm" }).click();
  await page.getByText("2. Xem lại trước khi che").waitFor();
  await page.locator("mark", { hasText: "Phượng Hoàng" }).waitFor(); // nhãn phòng vừa áp dụng
  // Bỏ chọn một chỗ (ví dụ Vietcombank nếu bị bắt là tổ chức), tự đánh dấu một chỗ bỏ sót
  const vcb = page.locator("mark", { hasText: "Vietcombank" });
  if (await vcb.count()) await vcb.first().click();
  await page.evaluate(() => {
    const span = [...document.querySelectorAll("span[data-start]")].find((s) => s.textContent.includes("12/2026/HĐDV"));
    const node = span.firstChild;
    const i = node.textContent.indexOf("12/2026/HĐDV");
    const r = document.createRange();
    r.setStart(node, i);
    r.setEnd(node, i + "12/2026/HĐDV".length);
    getSelection().removeAllRanges();
    getSelection().addRange(r);
    span.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
  });
  await page.locator("select").first().selectOption("BI_MAT");
  await page.getByRole("button", { name: "Che đoạn này" }).click();
  await page.locator("mark", { hasText: "12/2026/HĐDV" }).waitFor();
  await shot(page, "04-xem-lai-van-ban");
  await page.getByRole("button", { name: /^Che \d+ chỗ$/ }).click();
  await page.getByText("3. Bản đã che").waitFor();
  const masked = await page.locator("div.bg-teal-50").innerText();
  for (const v of ["Nguyễn Văn An", "0912 345 678", "an.nguyen", "079203001234", "0071000123456", "Phượng Hoàng", "12/2026/HĐDV"]) {
    if (masked.includes(v)) problems.push(`bản che văn bản còn "${v}"`);
  }
  await shot(page, "05-ket-qua-van-ban");

  // 4. Nhân viên che tệp .docx
  const docx = process.env.VG_DOCX;
  if (docx) {
    await page.getByRole("button", { name: "Tải tệp .docx" }).click();
    await page.locator("input[type=file]").setInputFiles(docx);
    await page.getByRole("button", { name: "Quét thông tin nhạy cảm" }).click();
    await page.getByText("2. Xem lại trước khi che").waitFor();
    await shot(page, "06-xem-lai-tep");
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: /và tải tệp \.docx/ }).click(),
    ]);
    const saved = join(OUT, "tep-da-che.docx");
    await download.saveAs(saved);
    await page.getByText("3. Bản đã che").waitFor();
    await shot(page, "07-ket-qua-tep");
    console.log(`Tệp đã che: ${saved} (${readFileSync(saved).length} byte), tên gợi ý: ${download.suggestedFilename()}`);
  }
  await logout(page);
} catch (e) {
  problems.push(`lỗi kịch bản: ${e.message}`);
  await shot(page, "loi").catch(() => {});
} finally {
  await browser.close();
}

if (problems.length) {
  console.log("CÓ VẤN ĐỀ:\n- " + problems.join("\n- "));
  process.exit(1);
}
console.log(`Kịch bản demo chạy hết, không lỗi. Ảnh trong ${OUT}`);
