import type { Bot } from "./types";

/** Từ đang gõ dạng "@abc" ngay trước con trỏ; null nếu không có. */
export function activeMention(text: string, caret: number): { query: string; start: number } | null {
  const before = text.slice(0, caret);
  const m = /(^|\s)@([\p{L}\w-]*)$/u.exec(before);
  if (!m) return null;
  return { query: m[2], start: before.length - m[2].length - 1 };
}

/** Bỏ dấu tiếng Việt + chữ thường. */
export function fold(s: string): string {
  return s
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase();
}

/** Bot khớp truy vấn @: ưu tiên handle bắt đầu bằng query, sau đó tên/vai trò chứa query. */
export function filterBots(bots: Bot[], query: string): Bot[] {
  const q = fold(query);
  const starts = bots.filter((b) => b.handle.startsWith(q) || fold(b.name).startsWith(q));
  const contains = bots.filter((b) => !starts.includes(b) && (fold(b.name).includes(q) || fold(b.role).includes(q)));
  return [...starts, ...contains];
}

/** Thay "@que" đang gõ bằng "@handle ". Trả về text mới và vị trí con trỏ. */
export function applyMention(text: string, start: number, caret: number, handle: string) {
  const insert = `@${handle} `;
  const next = text.slice(0, start) + insert + text.slice(caret);
  return { text: next, caret: start + insert.length };
}
