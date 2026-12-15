import clsx from "clsx";
import { ArrowDownUp, CalendarPlus, ChevronLeft, ChevronRight, ExternalLink, MapPin, Star } from "lucide-react";
import { useMemo, useState } from "react";
import { hhmm } from "../lib/time";
import { ActionBar, CardShell, CardTitle, useCardAction, vnd, type CardProps } from "./shell";

export type Showtime = {
  movie: string;
  start: string;
  end?: string;
  format?: string;
  language?: string;
  price_vnd?: number;
  cinema: string;
  address?: string | null;
  age_rating?: string | null;
  distance_km?: number;
  seats_left?: number;
  booking_url?: string;
};

/** Danh sách suất chiếu. Nút 📅 trên từng dòng gửi action `add_to_calendar` kèm `item_index`. */
export function ShowtimeListCard({ block, accent, messageId }: CardProps) {
  const items = (block.data.items as Showtime[]) ?? [];
  const addAction = block.actions.find((a) => a.id === "add_to_calendar");
  const { run } = useCardAction(block, messageId);
  const offset = Number(block.data.offset ?? 0);
  const total = typeof block.data.total === "number" ? block.data.total : undefined;
  return (
    <CardShell accent={accent} block={block}>
      <CardTitle>
        {String(block.data.title ?? "Suất chiếu")}
        {typeof block.data.subtitle === "string" && <span className="ml-1.5 font-normal text-faint">{block.data.subtitle}</span>}
      </CardTitle>
      {typeof block.data.note === "string" && <div className="mb-1 text-[12px] text-muted">{block.data.note}</div>}
      {items.length === 0 && <div className="text-[13px] text-muted">Không tìm thấy suất phù hợp.</div>}
      {total != null && total > items.length && (
        <div className="text-[12px] text-faint" data-testid="showtime-range">
          Suất {offset + 1}–{offset + items.length} / {total}
        </div>
      )}
      <ul className="divide-y divide-line/60">
        {items.map((s, i) => (
          <li key={i} className="flex items-center gap-2.5 py-1.5" data-row={i}>
            <span className="w-5 shrink-0 text-right text-[12px] text-faint tabular-nums">{offset + i + 1}</span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">
                <span className="tabular-nums">
                  {hhmm(s.start)}
                  {s.end ? `→${hhmm(s.end)}` : ""}
                </span>
                {" · "}
                {s.movie}
                {s.age_rating && <span className="ml-1 rounded border border-line px-1 text-[10px] font-normal text-faint">{s.age_rating}</span>}
              </span>
              <span className="flex flex-wrap gap-x-2 text-[12px] text-faint">
                {[s.format, s.language].filter(Boolean).join(" ")}
                {s.price_vnd != null && <span>{vnd(s.price_vnd)}</span>}
                <span className="inline-flex min-w-0 items-center gap-0.5" title={s.address ?? undefined}>
                  <MapPin size={11} className="shrink-0" />
                  <span className="truncate">
                    {s.cinema}
                    {s.address ? ` — ${s.address}` : ""}
                    {s.distance_km != null ? ` · ${s.distance_km.toFixed(1).replace(".", ",")} km` : ""}
                  </span>
                </span>
                {s.seats_left != null && <span>còn {s.seats_left} ghế</span>}
              </span>
            </span>
            {s.booking_url && (
              <a href={s.booking_url} target="_blank" rel="noreferrer" title="Đặt vé" className="text-faint hover:text-brand">
                <ExternalLink size={14} />
              </a>
            )}
            {addAction && (
              <button type="button" title={addAction.label} aria-label={`${addAction.label} suất ${i + 1}`}
                onClick={() => run(addAction, { item_index: i })} className="text-faint hover:text-brand">
                <CalendarPlus size={15} />
              </button>
            )}
          </li>
        ))}
      </ul>
      <ActionBar block={block} messageId={messageId} actions={block.actions.filter((a) => a.id !== "add_to_calendar")} />
    </CardShell>
  );
}

export type RoomRow = {
  name: string;
  kind?: string;
  rating?: number;
  review_count?: number;
  price_per_night_vnd?: number;
  total_vnd?: number;
  distance_km?: number;
  url?: string;
  source?: string;
};

type SortKey = "price_per_night_vnd" | "rating" | "distance_km";
const SORTS: { key: SortKey; label: string; dir: 1 | -1 }[] = [
  { key: "price_per_night_vnd", label: "Giá", dir: 1 },
  { key: "rating", label: "Điểm", dir: -1 },
  { key: "distance_km", label: "Khoảng cách", dir: 1 },
];

/** Bảng phòng nghỉ: sắp xếp phía client, phân trang `page_size` (mặc định 8). Thứ tự gốc do module tính. */
export function RoomTableCard({ block, accent, messageId }: CardProps) {
  const rows = (block.data.rows as RoomRow[]) ?? [];
  const pageSize = Number(block.data.page_size ?? 8);
  const [sort, setSort] = useState<SortKey | null>(null);
  const [page, setPage] = useState(0);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const dir = SORTS.find((s) => s.key === sort)!.dir;
    return [...rows].sort((a, b) => ((a[sort] ?? Infinity) - (b[sort] ?? Infinity)) * dir);
  }, [rows, sort]);
  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const view = sorted.slice(page * pageSize, page * pageSize + pageSize);
  const nights = Number(block.data.nights ?? 0);
  return (
    <CardShell accent={accent} block={block} bare>
      <div className="flex items-center gap-2 px-3.5 pt-2.5 pb-1.5">
        <div className="min-w-0 flex-1 truncate font-semibold">{String(block.data.title ?? "Phòng nghỉ")}</div>
        <ArrowDownUp size={13} className="text-faint" />
        {SORTS.map((s) => (
          <button key={s.key} type="button" onClick={() => { setSort(sort === s.key ? null : s.key); setPage(0); }}
            className={clsx("rounded-md px-1.5 py-0.5 text-[12px]", sort === s.key ? "bg-brand-soft text-brand" : "text-faint hover:text-fg")}>
            {s.label}
          </button>
        ))}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="border-y border-line text-left text-[11.5px] text-faint">
              <th className="px-3.5 py-1 font-medium">Tên</th>
              <th className="px-2 py-1 font-medium">Điểm</th>
              <th className="px-2 py-1 text-right font-medium">/đêm</th>
              {nights > 1 && <th className="px-2 py-1 text-right font-medium">{nights} đêm</th>}
              <th className="px-3.5 py-1 text-right font-medium">Cách</th>
            </tr>
          </thead>
          <tbody>
            {view.map((r, i) => (
              <tr key={`${r.name}-${i}`} className="border-b border-line/50 last:border-0" data-row={page * pageSize + i}>
                <td className="max-w-[240px] px-3.5 py-1.5">
                  {r.url ? (
                    <a href={r.url} target="_blank" rel="noreferrer" className="block truncate hover:text-brand hover:underline">{r.name}</a>
                  ) : (
                    <span className="block truncate">{r.name}</span>
                  )}
                  <span className="block truncate text-[11.5px] text-faint">{[r.kind, r.source].filter(Boolean).join(" · ")}</span>
                </td>
                <td className="px-2 py-1.5 whitespace-nowrap">
                  {r.rating != null ? (
                    <span className="inline-flex items-center gap-0.5"><Star size={11} className="fill-amber-400 text-amber-400" />{r.rating.toFixed(1)}
                      {r.review_count ? <span className="text-faint"> ({r.review_count})</span> : null}</span>
                  ) : "—"}
                </td>
                <td className="px-2 py-1.5 text-right whitespace-nowrap tabular-nums">{vnd(r.price_per_night_vnd)}</td>
                {nights > 1 && <td className="px-2 py-1.5 text-right whitespace-nowrap tabular-nums">{vnd(r.total_vnd)}</td>}
                <td className="px-3.5 py-1.5 text-right whitespace-nowrap tabular-nums">
                  {r.distance_km != null ? `${r.distance_km.toFixed(1).replace(".", ",")} km` : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="flex items-center justify-end gap-2 px-3.5 py-1.5 text-[12px] text-faint">
          <button type="button" aria-label="Trang trước" disabled={page === 0} onClick={() => setPage(page - 1)} className="disabled:opacity-40 hover:text-fg"><ChevronLeft size={15} /></button>
          <span data-testid="room-page">Trang {page + 1}/{pages}</span>
          <button type="button" aria-label="Trang sau" disabled={page >= pages - 1} onClick={() => setPage(page + 1)} className="disabled:opacity-40 hover:text-fg"><ChevronRight size={15} /></button>
        </div>
      )}
      {block.actions.length > 0 && <div className="px-3.5 pb-2.5"><ActionBar block={block} messageId={messageId} /></div>}
    </CardShell>
  );
}
