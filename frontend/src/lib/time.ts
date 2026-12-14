import { format, isSameDay, parseISO } from "date-fns";
import { vi } from "date-fns/locale";

/** Hiển thị theo giờ máy (Asia/Ho_Chi_Minh trên máy người dùng). Backend lưu UTC. */
export const toDate = (iso: string) => parseISO(iso);

export const hhmm = (iso: string) => format(toDate(iso), "HH:mm");

export function dayLabel(iso: string): string {
  const s = format(toDate(iso), "EEEE, dd/MM", { locale: vi });
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function shortDayLabel(d: Date): string {
  // "T3 15/12" — CN cho Chủ nhật
  const dow = d.getDay();
  const prefix = dow === 0 ? "CN" : `T${dow + 1}`;
  return `${prefix} ${format(d, "dd/MM")}`;
}

export const sameDay = (a: string, b: string) => isSameDay(toDate(a), toDate(b));

export function sourceStamp(iso: string): string {
  return format(toDate(iso), "HH:mm, dd/MM/yyyy");
}
