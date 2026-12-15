import { defineConfig } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

// E2E chạy trên bản build thật: python -m orbit --headless (backend + frontend/dist), ORBIT_HOME tạm.
const root = path.resolve(import.meta.dirname, "..");
const py = process.platform === "win32" ? path.join(root, ".venv", "Scripts", "python.exe") : path.join(root, ".venv", "bin", "python");
const port = Number(process.env.ORBIT_E2E_PORT ?? 8791);
const home = path.join(root, ".orbit", "e2e-home");
// Mỗi lần chạy e2e dùng DB sạch. Chỉ xoá ở tiến trình chính (worker cũng nạp file này khi server đang chạy).
if (!process.env.TEST_WORKER_INDEX) fs.rmSync(home, { recursive: true, force: true });
const e2eConfig = path.join(root, ".orbit", "e2e-config");
fs.mkdirSync(path.join(e2eConfig, "config"), { recursive: true });
// Venus đụng nguồn chưa duyệt → chỉ chờ duyệt 1 giây rồi báo (e2e không bao giờ gọi trang thật).
fs.writeFileSync(path.join(e2eConfig, "config", "settings.yaml"), "sources:\n  approval_timeout_seconds: 1\n");

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 30_000,
  reporter: [["list"]],
  outputDir: path.join(root, ".orbit", "test-results"),
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    viewport: { width: 1100, height: 700 },
    headless: true,
    locale: "vi-VN",
    timezoneId: "Asia/Ho_Chi_Minh",
  },
  webServer: {
    command: `"${py}" -m orbit --headless --port ${port} --home "${home}"`,
    cwd: root,
    url: `http://127.0.0.1:${port}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    // cấu hình rỗng: không đọc .env / profile.local.yaml thật → không gọi mạng, dữ liệu cố định
    env: { ORBIT_DEV_API: "1", ORBIT_CONFIG_DIR: e2eConfig },
  },
});
