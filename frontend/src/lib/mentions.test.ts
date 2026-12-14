import { describe, expect, it } from "vitest";
import { activeMention, applyMention, filterBots, fold } from "./mentions";
import type { Bot } from "./types";

const bot = (name: string, handle: string, role: string): Bot => ({
  module_id: handle,
  name,
  handle,
  role,
  icon: "bot",
  color: "#fff",
  avatar: "generic",
  intro: "",
  quick_actions: [],
  has_room: true,
});
const BOTS = [
  bot("Saturn", "saturn", "Lịch trình"),
  bot("Venus", "venus", "Suất chiếu phim"),
  bot("Jupiter", "jupiter", "Tìm phòng nghỉ"),
  bot("Terra", "terra", "Hệ thống"),
];

describe("activeMention", () => {
  it("nhận @ đang gõ ở cuối", () => {
    expect(activeMention("@ven", 4)).toEqual({ query: "ven", start: 0 });
    expect(activeMention("xin chào @sa", 12)).toEqual({ query: "sa", start: 9 });
    expect(activeMention("@", 1)).toEqual({ query: "", start: 0 });
  });
  it("bỏ qua email và chữ đã có dấu cách sau", () => {
    expect(activeMention("a@b", 3)).toBeNull();
    expect(activeMention("@venus ", 7)).toBeNull();
  });
});

describe("filterBots", () => {
  it("@ven → Venus đứng đầu", () => {
    expect(filterBots(BOTS, "ven")[0].name).toBe("Venus");
  });
  it("tìm theo vai trò không dấu", () => {
    expect(filterBots(BOTS, "phong").map((b) => b.name)).toEqual(["Jupiter"]);
  });
  it("query rỗng → tất cả", () => {
    expect(filterBots(BOTS, "")).toHaveLength(4);
  });
});

describe("applyMention / fold", () => {
  it("thay @que bằng @handle + dấu cách", () => {
    expect(applyMention("hi @ve tối", 3, 6, "venus")).toEqual({ text: "hi @venus  tối", caret: 10 });
  });
  it("fold bỏ dấu", () => {
    expect(fold("Đặt Phòng")).toBe("dat phong");
  });
});
