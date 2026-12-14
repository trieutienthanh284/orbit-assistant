// Xuất assets/icon.svg → PNG nhiều cỡ (Chromium của Playwright) → assets/orbit.ico (Pillow).
// Chạy: node scripts/make_icon.mjs   (từ thư mục gốc repo, cần frontend/node_modules)
import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const require = createRequire(path.join(root, "frontend", "package.json"));
const { chromium } = require("@playwright/test");

const svg = fs.readFileSync(path.join(root, "assets", "icon.svg"), "utf8");
const sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256];
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "orbit-icon-"));
const browser = await chromium.launch();
const page = await browser.newPage();
for (const s of sizes) {
  await page.setViewportSize({ width: s, height: s });
  const sized = svg.replace(/width="64" height="64"/, `width="${s}" height="${s}"`);
  await page.setContent(`<html><body style="margin:0;background:transparent">${sized}</body></html>`);
  await page.screenshot({ path: path.join(tmp, `${s}.png`), omitBackground: true, clip: { x: 0, y: 0, width: s, height: s } });
}
await browser.close();
fs.copyFileSync(path.join(tmp, "256.png"), path.join(root, "assets", "icon-256.png"));

const py = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
execFileSync(py, ["-c", `
import sys
from pathlib import Path
from PIL import Image
tmp, out = Path(sys.argv[1]), Path(sys.argv[2])
sizes = [int(p.stem) for p in tmp.glob("*.png")]
imgs = {s: Image.open(tmp / f"{s}.png").convert("RGBA") for s in sizes}
big = imgs[max(sizes)]
big.save(out, format="ICO", sizes=[(s, s) for s in sorted(sizes)], append_images=[imgs[s] for s in sorted(sizes)])
print("ico:", out, sorted(sizes))
`, tmp, path.join(root, "assets", "orbit.ico")], { stdio: "inherit" });
fs.rmSync(tmp, { recursive: true, force: true });
