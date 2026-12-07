import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Chạy thử: backend ở 127.0.0.1:8000. Vite chuyển /api sang backend nên trình duyệt chỉ thấy một nguồn
// (không cần CORS). Chỉ nghe 127.0.0.1: tài liệu không đi ra mạng LAN (Q15 = c).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8000", "/health": "http://127.0.0.1:8000" },
  },
  build: { sourcemap: false },
});
