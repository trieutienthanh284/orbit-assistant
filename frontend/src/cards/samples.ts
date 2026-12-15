import type { Block } from "../lib/types";

/** Mẫu cho trang dev /#/cards — dữ liệu giả hoàn toàn. */
const src = (name: string) => [{ name, url: "https://example.com", fetched_at: "2026-12-15T12:42:00Z" }];
const b = (type: string, owner: string, data: Record<string, unknown>, extra: Partial<Block> = {}): Block => ({
  id: `sample_${type}_${owner}`,
  type,
  owner_module: owner,
  data,
  actions: [],
  meta: { sources: [] },
  ...extra,
});
const act = (id: string, label: string, style: "primary" | "secondary" | "danger" | "link" = "secondary", payload = {}) => ({ id, label, style, payload });

export const SAMPLE_BLOCKS: Block[] = [
  b("text", "router", { markdown: "**Mercury** chuyển tin cho đúng bot. Ví dụ *nghiêng*, [link](https://example.com) và danh sách:\n- Mục một\n- Mục hai" }),
  b("notice", "system", { level: "info", title: "Thông tin", message: "Đây là thông báo dạng **info**." }),
  b("notice", "system", { level: "success", message: "Đã lưu thay đổi." }),
  b("notice", "system", {
    level: "warning", title: "Cấu hình còn thiếu (2)", message: "Điền các khóa còn thiếu vào `.env`.",
    items: [{ label: "GEMINI_API_KEY", ok: false }, { label: "ORS_API_KEY", ok: true }, { label: "NOMINATIM_EMAIL", ok: false }],
  }),
  b("notice", "system", {
    level: "error", title: "⚠️ Nguồn Rạp Giả đang lỗi",
    message: "Nguồn **Rạp Giả** đang lỗi: *cấu trúc trang thay đổi*. File cần sửa: `modules/cinema/sources/fake.py`.",
  }, { actions: [act("open_url", "Mở trang", "link", { url: "https://example.com" }), act("retry_source", "Thử lại"), act("disable_source", "Tạm tắt nguồn", "danger")] }),
  b("event_list", "schedule", {
    title: "Lịch hôm nay",
    days: [
      { date: "2026-12-15T00:00:00+07:00", events: [
        { title: "Ngày lễ giả", start: "2026-12-15T00:00:00+07:00", end: "2026-12-16T00:00:00+07:00", all_day: true, holiday: true, color: "#9AA0A6" },
        { title: "📚 Tự học: Môn Giả", start: "2026-12-15T08:00:00+07:00", end: "2026-12-15T10:30:00+07:00", color: "#F6BF26", conflict: true },
        { title: "📂 Họp Đồ án Giả", start: "2026-12-15T10:00:00+07:00", end: "2026-12-15T11:00:00+07:00", color: "#8E24AA", conflict: true },
        { title: "Có thể rảnh", start: "2026-12-15T12:00:00+07:00", end: "2026-12-15T13:00:00+07:00", free: true },
        { title: "🔢 Lớp học giả", start: "2026-12-15T14:10:00+07:00", end: "2026-12-15T16:40:00+07:00", color: "#33B679", location: "Toà nhà A", travel_min: 25 },
      ] },
      { date: "2026-12-16T00:00:00+07:00", events: [] },
    ],
  }),
  b("event_draft", "schedule", {
    title: "🎬 Xem phim: Phim Giả", start: "2026-12-15T20:15:00+07:00", end: "2026-12-15T22:28:00+07:00",
    location: "Rạp Giả", color: "#F4511E", color_name: "Cam (giải trí)", reminder_minutes: 60, travel: { minutes: 20, rough: false },
  }, { actions: [act("confirm", "Xác nhận", "primary"), act("cancel", "Huỷ")] }),
  b("event_draft", "schedule", {
    draft_id: "d_sample2", title: "🛵🔧 Bảo dưỡng xe", start: "2026-12-16T09:00:00+07:00", end: "2026-12-16T11:00:00+07:00",
    location: "Tiệm Xe Giả", color: "#F4511E", color_name: "Tangerine", reminder_minutes: 60, calendar: "Lịch chính",
    events: [
      { title: "🛵 Di chuyển: Nhà → Tiệm Xe Giả", start: "2026-12-16T08:40:00+07:00", end: "2026-12-16T09:00:00+07:00", color: "#616161", travel: true },
      { title: "🛵🔧 Bảo dưỡng xe", start: "2026-12-16T09:00:00+07:00", end: "2026-12-16T11:00:00+07:00", color: "#F4511E" },
      { title: "🛵 Di chuyển: Tiệm Xe Giả → Nhà", start: "2026-12-16T11:00:00+07:00", end: "2026-12-16T11:20:00+07:00", color: "#616161", travel: true },
    ],
  }, { id: "sample_event_draft_plan", actions: [act("confirm", "Xác nhận", "primary"), act("cancel", "Huỷ")] }),
  b("event_draft", "schedule", {
    draft_id: "d_sample3", title: "Gặp bạn cũ", start: "2026-12-16T18:00:00+07:00", end: "2026-12-16T19:00:00+07:00",
    category: "other", color_name: "Mặc định", reminder_minutes: 60, calendar: "Lịch chính",
    category_options: [{ id: "personal", label: "Sinh hoạt cá nhân" }, { id: "sport", label: "Thể thao" }, { id: "movie", label: "Giải trí – xem phim" }],
  }, { id: "sample_event_draft_unknown", actions: [act("confirm", "Xác nhận", "primary"), act("cancel", "Huỷ")] }),
  b("conflict_warning", "schedule", {
    message: "Sự kiện mới",
    new_event: { title: "Họp nhóm", start: "2026-12-15T19:00:00+07:00", end: "2026-12-15T20:00:00+07:00" },
    conflicts: [{ title: "📚 Tự học", start: "2026-12-15T19:30:00+07:00", end: "2026-12-15T21:00:00+07:00", color: "#7986CB" }],
  }, { actions: [act("force", "Vẫn tạo", "primary"), act("other_time", "Chọn giờ khác"), act("cancel", "Huỷ")] }),
  b("slot_options", "schedule", {
    title: "Chọn khung giờ tự học",
    options: [
      { id: "a", label: "Sớm", start: "2026-12-19T08:00:00+07:00", end: "2026-12-19T10:00:00+07:00", travel_before: 20 },
      { id: "b", start: "2026-12-19T14:00:00+07:00", end: "2026-12-19T16:00:00+07:00", note: "trống cả buổi chiều" },
      { id: "c", label: "Muộn", start: "2026-12-19T19:30:00+07:00", end: "2026-12-19T21:30:00+07:00", travel_before: 30, travel_after: 30 },
    ],
  }, { actions: [act("choose", "Chọn", "primary"), act("cancel", "Huỷ")] }),
  b("event_created", "schedule", {
    title: "🎬 Xem phim: Phim Giả", start: "2026-12-15T20:15:00+07:00", end: "2026-12-15T22:28:00+07:00",
    html_link: "https://calendar.google.com", calendar: "Lịch chính",
  }, { actions: [act("undo", "Hoàn tác")] }),
  b("showtime_list", "cinema", {
    title: "Phim Giả", subtitle: "hôm nay · 19:00–23:59 · gần nhà nhất", total: 14, offset: 0,
    items: [
      { movie: "Phim Giả", start: "2026-12-15T19:30:00+07:00", end: "2026-12-15T21:40:00+07:00", format: "2D", language: "PĐ", price_vnd: 90000, cinema: "Rạp Giả Trung Tâm", address: "1 Phố Giả, Hà Nội", age_rating: "T13", distance_km: 2.1, seats_left: 40 },
      { movie: "Phim Giả", start: "2026-12-15T20:15:00+07:00", end: "2026-12-15T22:28:00+07:00", format: "IMAX", language: "PĐ", price_vnd: 160000, cinema: "Rạp Giả Phía Tây", distance_km: 4.8, booking_url: "https://example.com" },
    ],
  }, { actions: [act("add_to_calendar", "📅 Thêm vào lịch", "primary"), act("more", "Xem thêm suất")], meta: { sources: src("Nguồn Phim Giả") } }),
  b("room_table", "room", {
    title: "Phòng gần Hồ Giả · 2 đêm", nights: 2, page_size: 3,
    rows: [
      { name: "Khách sạn Giả A", kind: "Khách sạn", rating: 8.6, review_count: 512, price_per_night_vnd: 650000, total_vnd: 1300000, distance_km: 1.2, url: "https://example.com", source: "Nguồn Giả 1" },
      { name: "Homestay Giả B", kind: "Homestay", rating: 9.1, review_count: 88, price_per_night_vnd: 480000, total_vnd: 960000, distance_km: 3.4, source: "Nguồn Giả 2" },
      { name: "Nhà nghỉ Giả C", kind: "Nhà nghỉ", rating: 7.4, price_per_night_vnd: 300000, total_vnd: 600000, distance_km: 0.6, source: "Nguồn Giả 1" },
      { name: "Khách sạn Giả D", kind: "Khách sạn", rating: 8.0, review_count: 230, price_per_night_vnd: 900000, total_vnd: 1800000, distance_km: 5.2, source: "Nguồn Giả 2" },
    ],
  }, { meta: { sources: src("Nguồn Giả 1"), collapsible: true } }),
  b("approval_request", "system", { source_id: "fake", name: "Rạp Giả", domain: "rap-gia.example", purpose: "Lấy suất chiếu", requester: "Venus" },
    { actions: [act("approve", "Duyệt", "primary"), act("deny", "Từ chối", "danger")] }),
  b("approval_request", "system", { source_id: "fake2", name: "Nguồn Giả 2", domain: "nguon2.example", purpose: "Tìm phòng", requester: "Jupiter" },
    { meta: { sources: [], state: "approved" } }),
  b("source_status", "system", {
    items: [
      { id: "nominatim", name: "Nominatim (OpenStreetMap)", module_id: "core", status: "approved", health: "ok", last_ok_at: "2026-12-15T12:00:00Z" },
      { id: "fake", name: "Rạp Giả", module_id: "cinema", status: "approved", health: "broken", last_error_label: "cấu trúc trang thay đổi" },
      { id: "fake2", name: "Nguồn Giả 2", module_id: "room", status: "pending", health: "unknown" },
    ],
  }),
  b("profile_confirm", "system", {
    title: "Xác nhận địa chỉ nhà",
    changes: [
      { key: "home.address", label: "Địa chỉ nhà", old: "—", new: "1 Phố Giả, Phường Giả, Hà Nội" },
      { key: "home.lat", label: "Vĩ độ", old: "—", new: "21.0285" },
    ],
    place: { display_name: "1, Phố Giả, Phường Giả, Hà Nội, Việt Nam", lat: 21.0285, lon: 105.8542, osm_url: "https://www.openstreetmap.org", precision_label: "chỉ tới tên đường" },
    note: "Kết quả chỉ tới tên đường — nên kiểm tra trên bản đồ.",
  }, { actions: [act("confirm", "Xác nhận", "primary"), act("manual_coords", "Nhập tọa độ thủ công"), act("cancel", "Huỷ")] }),
  b("task_summary", "cinema", { task_id: "task_sample", summary: "Tìm suất Phim Giả tối nay — đã chọn 20:15 Rạp Giả", message_count: 6 }),
  b("bot_chips", "router", { message: "Bạn muốn gửi cho bot nào?" }, { actions: [act("pick_bot", "@Saturn", "secondary", { handle: "saturn" }), act("pick_bot", "@Venus", "secondary", { handle: "venus" })] }),
];
