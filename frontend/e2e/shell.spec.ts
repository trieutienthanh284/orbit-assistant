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
  // cỡ mặc định 1100×700: sidebar 232px, panel phải không chiếm cột
  await expect(page.getByTestId("right-panel")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Sảnh Orbit" })).toBeVisible();
  expect((await sidebar.boundingBox())!.width).toBe(232);
  const composer = (await page.getByRole("textbox", { name: "Soạn tin nhắn" }).boundingBox())!;
  expect(composer.y + composer.height).toBeLessThanOrEqual(700); // composer nằm trọn trong cửa sổ
  // avatar hành tinh SVG + badge icon
  await expect(sidebar.locator('[data-planet="saturn"] svg').first()).toBeVisible();
  await shot(page, "01-lobby-dark");
});

test("Sảnh: gõ @ven gợi ý Venus, gửi thì Terra xin duyệt nguồn và Venus trả lời", async ({ page }) => {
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
  const venus = page.locator('[data-testid="bot-message"][data-bot="cinema"]');
  await expect(venus.first()).toBeVisible();
  const before = await venus.count();
  const routed = await page.getByTestId("system-line").count();
  await box.fill("thế còn suất muộn hơn?");
  await page.keyboard.press("Enter");
  await expect(venus).toHaveCount(before + 1);
  await expect(page.getByTestId("system-line")).toHaveCount(routed); // đi thẳng tới Venus, không qua Mercury
});

test("Sảnh: 'ok cảm ơn' chốt task thành chip; câu không @ được Mercury chuyển cho Venus", async ({ page }) => {
  await open(page);
  const box = page.getByRole("textbox", { name: "Soạn tin nhắn" });
  await box.fill("@venus ok cảm ơn");
  await page.keyboard.press("Enter");
  const chip = page.getByTestId("task-summary").last();
  await expect(chip).toBeVisible();
  await expect(chip).toContainText("Đã chốt: tối nay có phim gì hay");
  // tin "@venus ok cảm ơn" thuộc task đã đóng → ẩn khỏi luồng chính
  await expect(page.getByTestId("user-bubble").filter({ hasText: "ok cảm ơn" })).toHaveCount(0);
  await chip.click();
  await expect(page.getByTestId("task-history").last()).toContainText("thế còn suất muộn hơn?");
  await box.fill("tối nay có phim gì hay không");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("system-line").last()).toHaveText("↪ Mercury chuyển cho @Venus");
  await expect(page.locator('[data-testid="bot-message"][data-bot="cinema"]').last()).toContainText("duyệt");
  await shot(page, "09-routing-and-summary");
});

test("Terra báo thiếu cấu hình trong phòng riêng (không có key)", async ({ page }) => {
  await open(page);
  await page.locator('[data-room="dm:system"]').click();
  const list = page.getByTestId("checklist").first();
  await expect(list).toBeVisible();
  await expect(list).toContainText("GEMINI_API_KEY");
  const box = page.getByRole("textbox", { name: "Soạn tin nhắn" });
  await box.fill("nguồn");
  await page.keyboard.press("Enter");
  await expect(page.locator('[data-block-type="source_status"]').last()).toContainText("OpenRouteService");
  await shot(page, "10-terra");
});

test("/#/cards: mẫu đủ mọi type card, không có card tạm", async ({ page }) => {
  await page.goto("/#/cards");
  const gallery = page.getByTestId("cards-gallery");
  await expect(gallery).toBeVisible();
  const types = await gallery.locator("[data-sample]").evaluateAll((els) => [...new Set(els.map((e) => e.getAttribute("data-sample")))]);
  for (const t of ["text", "notice", "event_list", "event_draft", "conflict_warning", "slot_options", "event_created", "showtime_list",
    "room_table", "approval_request", "source_status", "profile_confirm", "task_summary", "bot_chips"]) {
    expect(types).toContain(t);
  }
  await expect(gallery.getByText("Chưa có giao diện cho card")).toHaveCount(0);
  await expect(gallery.getByTestId("source-footer").first()).toContainText("lấy lúc");
  // lịch: đánh dấu trùng giờ ⚠, ngày lễ; bản nháp 3 sự kiện (F6); nhóm chưa rõ → dropdown
  await expect(gallery.locator('[data-sample="event_list"] [data-conflict="1"]')).toHaveCount(2);
  await expect(gallery.locator('[data-sample="event_list"]')).toContainText("Ngày lễ");
  await expect(gallery.getByTestId("draft-events").locator("li")).toHaveCount(3);
  await expect(gallery.getByRole("combobox", { name: "Nhóm sự kiện" })).toBeVisible();
  const shows = gallery.locator('[data-sample="showtime_list"]');
  await expect(shows).toContainText("1 Phố Giả, Hà Nội");
  await expect(shows.getByTestId("showtime-range")).toHaveText("Suất 1–2 / 14");
  await shows.screenshot({ path: path.join(SHOTS, "15-card-showtimes.png") });
  await gallery.locator('[data-sample="event_list"]').screenshot({ path: path.join(SHOTS, "13-card-event-list.png") });
  await gallery.getByTestId("draft-events").locator("..").screenshot({ path: path.join(SHOTS, "14-card-plan-draft.png") });
  // room_table: phân trang + sắp xếp phía client
  const table = gallery.locator('[data-sample="room_table"]');
  await expect(table.getByTestId("room-page")).toHaveText("Trang 1/2");
  await table.getByRole("button", { name: "Giá" }).click();
  await expect(table.locator("tbody tr").first()).toContainText("Nhà nghỉ Giả C");
  await page.setViewportSize({ width: 1100, height: 2600 });
  await shot(page, "11-cards-dark");
  await gallery.getByRole("button", { name: "Giao diện sáng" }).click();
  await shot(page, "12-cards-light");
  await gallery.getByRole("button", { name: "Giao diện tối" }).click();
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
  // chưa có OAuth (cấu hình e2e rỗng) → Saturn hướng dẫn kết nối, không lỗi
  await expect(page.locator('[data-testid="bot-message"][data-bot="schedule"]').last()).toContainText("Chưa kết nối Google Calendar");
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

test("Cỡ mặc định: nút panel mở ngăn trượt 288px, Esc / bấm ra ngoài để đóng", async ({ page }) => {
  await open(page);
  const panel = page.getByTestId("right-panel");
  await expect(panel).toHaveCount(0);
  await page.getByTestId("panel-toggle").click();
  await expect(panel).toBeVisible();
  await expect(panel).toHaveAttribute("data-overlay", "1");
  expect((await panel.boundingBox())!.width).toBe(288);
  await shot(page, "06-overlay-1100");
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.getByTestId("panel-toggle").click();
  await page.getByTestId("panel-backdrop").click({ position: { x: 20, y: 300 } });
  await expect(panel).toHaveCount(0);
});

test("Cửa sổ rộng ≥ 1240px: panel là cột cố định, bật/tắt được", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 880 });
  await open(page);
  const panel = page.getByTestId("right-panel");
  await expect(panel).toBeVisible();
  await expect(panel).toHaveAttribute("data-overlay", "0");
  expect((await panel.boundingBox())!.width).toBe(288);
  await shot(page, "07-wide-1400");
  await page.getByTestId("panel-toggle").click();
  await expect(panel).toHaveCount(0);
  await page.getByTestId("panel-toggle").click();
  await expect(panel).toBeVisible();
});

test("Cửa sổ hẹp < 960px: sidebar thành dải icon, vẫn chuyển phòng được", async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 600 });
  await open(page);
  const sidebar = page.getByRole("complementary", { name: "Thanh bên" });
  await expect(sidebar).toHaveAttribute("data-rail", "1");
  expect((await sidebar.boundingBox())!.width).toBe(68);
  await sidebar.locator('[data-room="dm:cinema"]').click();
  await expect(page.getByRole("textbox", { name: "Soạn tin nhắn" })).toHaveAttribute("placeholder", "Nhắn cho Venus…");
  await shot(page, "08-rail-900");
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
