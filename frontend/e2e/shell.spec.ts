import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

const SHOTS = path.resolve(import.meta.dirname, "..", "..", ".orbit", "screenshots");
const shot = async (page: Page, name: string) => {
  await page.waitForTimeout(300); // chờ hiệu ứng xuất hiện (150–200ms) chạy xong
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`) });
};

test.describe.configure({ mode: "serial" });

async function open(page: Page) {
  await page.goto("/");
  await expect(page.locator('[data-ready="1"]')).toBeVisible();
}

async function ensureDark(page: Page) {
  if ((await page.locator("html").getAttribute("data-theme")) !== "dark") {
    await page.getByTestId("theme-toggle").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  }
}

test("bố cục 3 cột: sidebar, khung chat, panel phải", async ({ page }) => {
  await open(page);
  await ensureDark(page);
  const sidebar = page.getByRole("complementary", { name: "Thanh bên" });
  await expect(sidebar).toBeVisible();
  await expect(sidebar.getByText("ORBIT", { exact: true })).toBeVisible();
  for (const [id, name] of [["lobby", "Sảnh Orbit"], ["dm:schedule", "Saturn"], ["dm:cinema", "Venus"], ["dm:room", "Jupiter"], ["dm:system", "Terra"]]) {
    await expect(sidebar.locator(`[data-room="${id}"]`)).toContainText(name);
  }
  // Mercury không có phòng riêng
  await expect(sidebar.locator('[data-room="dm:router"]')).toHaveCount(0);
  await expect(page.getByTestId("right-panel")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sảnh Orbit" })).toBeVisible();
  expect((await sidebar.boundingBox())!.width).toBe(264);
  expect((await page.getByTestId("right-panel").boundingBox())!.width).toBe(320);
  // avatar hành tinh SVG + badge icon
  await expect(sidebar.locator('[data-planet="saturn"] svg').first()).toBeVisible();
  await shot(page, "01-lobby-dark");
});

test("Sảnh: gõ @ven gợi ý Venus, gửi thì Venus trả lời giữ chỗ", async ({ page }) => {
  await open(page);
  const box = page.getByRole("textbox", { name: "Soạn tin nhắn" });
  await box.click();
  await box.pressSequentially("@ven");
  const list = page.getByRole("listbox", { name: "Chọn bot" });
  await expect(list).toBeVisible();
  await expect(list.getByRole("option").first()).toContainText("Venus");
  await shot(page, "02-mention-popover");
  await page.keyboard.press("Enter");
  await expect(box).toHaveValue("@venus ");
  await box.pressSequentially("tối nay có phim gì hay");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("user-bubble").last()).toContainText("@venus tối nay có phim gì hay");
  const reply = page.locator('[data-testid="bot-message"][data-bot="cinema"]').last();
  await expect(reply).toBeVisible();
  await expect(reply).toContainText("Venus");
  await expect(box).toHaveValue("");
  await shot(page, "03-venus-reply");
});

test("Sảnh: phím ↑↓ chọn bot trong popover", async ({ page }) => {
  await open(page);
  const box = page.getByRole("textbox", { name: "Soạn tin nhắn" });
  await box.click();
  await box.pressSequentially("@");
  const options = page.getByRole("listbox", { name: "Chọn bot" }).getByRole("option");
  await expect(options).toHaveCount(4);
  await page.keyboard.press("ArrowDown");
  await expect(options.nth(1)).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("listbox", { name: "Chọn bot" })).toHaveCount(0);
});

test("Sảnh: tin không @ trong 10 phút sau khi Venus trả lời → coi là trả lời tiếp Venus", async ({ page }) => {
  await open(page);
  // Sau test trước Venus vừa trả lời trong 10 phút → tin không @ được coi là trả lời tiếp Venus (F1).
  const box = page.getByRole("textbox", { name: "Soạn tin nhắn" });
  await box.fill("thế còn suất muộn hơn?");
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-testid="bot-message"][data-bot="cinema"]').last()).toContainText("suất muộn hơn");
});

test("Phòng riêng: không cần @, có chip thao tác nhanh", async ({ page }) => {
  await open(page);
  await page.locator('[data-room="dm:schedule"]').click();
  await expect(page.getByText("Lịch trình").first()).toBeVisible();
  const box = page.getByRole("textbox", { name: "Soạn tin nhắn" });
  await expect(box).toHaveAttribute("placeholder", "Nhắn cho Saturn…");
  await page.getByRole("button", { name: "Lịch hôm nay" }).click();
  await expect(page.locator('[data-testid="bot-message"][data-bot="schedule"]').last()).toBeVisible();
  await box.fill("lịch tuần này");
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-testid="bot-message"][data-bot="schedule"]')).toHaveCount(2);
  await shot(page, "04-saturn-dm");
});

test("Đổi sáng/tối, tải lại vẫn nhớ", async ({ page }) => {
  await open(page);
  await ensureDark(page);
  await page.getByTestId("theme-toggle").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.reload();
  await expect(page.locator('[data-ready="1"]')).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  // lịch sử Sảnh vẫn còn sau khi tải lại
  await expect(page.getByTestId("user-bubble").first()).toBeVisible();
  await expect(page.locator('[data-testid="bot-message"][data-bot="cinema"]').first()).toBeVisible();
  await shot(page, "05-lobby-light");
  await page.getByTestId("theme-toggle").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("Panel phải tự ẩn khi cửa sổ < 1280px, bật/tắt được", async ({ page }) => {
  await open(page);
  await expect(page.getByTestId("right-panel")).toBeVisible();
  await page.getByTestId("panel-toggle").click();
  await expect(page.getByTestId("right-panel")).toHaveCount(0);
  await page.getByTestId("panel-toggle").click();
  await expect(page.getByTestId("right-panel")).toBeVisible();
  await page.setViewportSize({ width: 1180, height: 760 });
  await expect(page.getByTestId("right-panel")).toHaveCount(0);
  await shot(page, "06-narrow-1180");
});

test("300 tin: chỉ render phần đang thấy, cuộn lên tải thêm tới tin đầu tiên", async ({ page, request }) => {
  const res = await request.post("/api/dev/seed?room_id=dm:room&count=300");
  expect(res.ok()).toBeTruthy();
  await open(page);
  await page.locator('[data-room="dm:room"]').click();
  await expect(page.getByText("Tin nhắn mẫu số 300")).toBeVisible();
  const rendered = await page.locator("[data-message-id]").count();
  expect(rendered).toBeLessThan(60); // virtualization: không render cả 300
  await shot(page, "07-seeded-bottom");
  const scroller = page.locator('[data-testid="virtuoso-scroller"]');
  const t0 = Date.now();
  for (let i = 0; i < 40; i++) {
    await scroller.evaluate((el) => (el.scrollTop = 0));
    if (await page.getByText("Tin nhắn mẫu số 1", { exact: true }).isVisible()) break;
    await page.waitForTimeout(150);
  }
  await expect(page.getByText("Tin nhắn mẫu số 1", { exact: true })).toBeVisible();
  await expect(page.getByText("Bắt đầu cuộc trò chuyện")).toBeVisible();
  expect(Date.now() - t0).toBeLessThan(15_000);
  await shot(page, "08-seeded-top");
});
