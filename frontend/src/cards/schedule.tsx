import { format } from "date-fns";
import { vi } from "date-fns/locale";
import { AlertTriangle, CalendarCheck2, Car, Clock3, ExternalLink, MapPin } from "lucide-react";
import { useEffect, useState } from "react";
import { sendAction } from "../lib/ws";
import { hhmm, toDate } from "../lib/time";
import { ActionBar, CardShell, CardTitle, StateBadge, useCardAction, type CardProps } from "./shell";

/** Dữ liệu card lịch (spec 4.5). Thời gian ISO 8601 (UTC hoặc có offset); hiển thị theo giờ máy (Asia/Ho_Chi_Minh). */
export type CalEvent = {
  id?: string;
  title: string;
  start: string;
  end?: string;
  all_day?: boolean;
  color?: string;
  location?: string;
  travel_min?: number;
  holiday?: boolean;
  free?: boolean;
  conflict?: boolean;
  travel?: boolean;
};

const dayTitle = (iso: string) => {
  const s = format(toDate(iso), "EEEE, dd/MM", { locale: vi });
  return s.charAt(0).toUpperCase() + s.slice(1);
};
const range = (e: { start: string; end?: string; all_day?: boolean }) =>
  e.all_day ? "Cả ngày" : e.end ? `${hhmm(e.start)}–${hhmm(e.end)}` : hhmm(e.start);

function EventRow({ e }: { e: CalEvent }) {
  return (
    <li className="flex items-start gap-2 py-1" data-conflict={e.conflict ? "1" : undefined}>
      <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full" style={{ background: e.color ?? "var(--brand)" }} />
      <span className="w-[92px] shrink-0 text-[13px] text-muted tabular-nums">{range(e)}</span>
      <span className="min-w-0 flex-1">
        <span className="block">
          {e.conflict && (
            <span className="mr-1 text-amber-400" title="Trùng giờ">
              ⚠
            </span>
          )}
          {e.title}
          {e.holiday && <span className="ml-1.5 rounded bg-surface-2 px-1 text-[11px] text-faint">Ngày lễ</span>}
          {e.free && <span className="ml-1.5 rounded bg-surface-2 px-1 text-[11px] text-faint">Rảnh</span>}
        </span>
        {(e.location || e.travel_min) && (
          <span className="flex flex-wrap gap-x-3 text-[12px] text-faint">
            {e.location && (
              <span className="inline-flex items-center gap-1">
                <MapPin size={11} /> {e.location}
              </span>
            )}
            {e.travel_min ? (
              <span className="inline-flex items-center gap-1">
                <Car size={11} /> {e.travel_min} phút đi
              </span>
            ) : null}
          </span>
        )}
      </span>
    </li>
  );
}

export function EventListCard({ block, accent, messageId }: CardProps) {
  const days = (block.data.days as { date: string; label?: string; events: CalEvent[] }[]) ?? [];
  return (
    <CardShell accent={accent} block={block}>
      {typeof block.data.title === "string" && <CardTitle>{block.data.title}</CardTitle>}
      {days.length === 0 && <div className="text-[13px] text-muted">{String(block.data.empty_text ?? "Không có sự kiện.")}</div>}
      {days.map((d) => (
        <div key={d.date} className="mt-1 first:mt-0">
          <div className="text-[11.5px] font-semibold tracking-wide text-faint uppercase">{d.label ?? dayTitle(d.date)}</div>
          {d.events.length ? (
            <ul className="divide-y divide-line/60">
              {d.events.map((e, i) => (
                <EventRow key={e.id ?? i} e={e} />
              ))}
            </ul>
          ) : (
            <div className="py-1 text-[13px] text-faint">Trống</div>
          )}
        </div>
      ))}
      <ActionBar block={block} messageId={messageId} />
    </CardShell>
  );
}

const toLocalInput = (iso?: string) => (iso ? format(toDate(iso), "yyyy-MM-dd'T'HH:mm") : "");
const fromLocalInput = (v: string) => (v ? `${v}:00+07:00` : null);

/** Bản nháp sự kiện: sửa trực tiếp các trường, rồi [Xác nhận] gửi kèm giá trị đã sửa. */
export function EventDraftCard({ block, accent, messageId }: CardProps) {
  const d = block.data as CalEvent & {
    color_name?: string;
    reminder_minutes?: number;
    calendar?: string;
    travel?: { minutes: number; back_minutes?: number; rough?: boolean; from?: string };
    draft_id?: string;
    category?: string;
    category_options?: { id: string; label: string }[] | null;
    events?: CalEvent[];
  };
  const multi = (d.events?.length ?? 0) > 1;
  const locked = Boolean(block.meta?.state);
  const [title, setTitle] = useState(d.title ?? "");
  const [start, setStart] = useState(toLocalInput(d.start));
  const [end, setEnd] = useState(toLocalInput(d.end));
  const [location, setLocation] = useState(d.location ?? "");
  // card được cập nhật tại chỗ (vd đổi nhóm) → đồng bộ lại ô nhập
  useEffect(() => setTitle(d.title ?? ""), [d.title]);
  const fields = multi ? { title, location } : { title, start: fromLocalInput(start), end: fromLocalInput(end), location };
  const input =
    "w-full rounded-md border border-line bg-surface-2 px-2 py-1 text-[13px] outline-none focus:border-brand disabled:opacity-70";
  return (
    <CardShell accent={d.color ?? accent} block={block}>
      <CardTitle right={<StateBadge state={block.meta?.state} />}>Bản nháp sự kiện</CardTitle>
      <div className="grid grid-cols-[72px_1fr] items-center gap-x-2 gap-y-1.5 text-[13px]">
        <label className="text-faint">Tên</label>
        <input className={input} value={title} onChange={(e) => setTitle(e.target.value)} disabled={locked} aria-label="Tên sự kiện" />
        <label className="text-faint">Bắt đầu</label>
        <input type="datetime-local" className={input} value={start} onChange={(e) => setStart(e.target.value)} disabled={locked || multi} aria-label="Bắt đầu" />
        <label className="text-faint">Kết thúc</label>
        <input type="datetime-local" className={input} value={end} onChange={(e) => setEnd(e.target.value)} disabled={locked || multi} aria-label="Kết thúc" />
        <label className="text-faint">Địa điểm</label>
        <input className={input} value={location} onChange={(e) => setLocation(e.target.value)} disabled={locked} aria-label="Địa điểm" />
        {d.category_options && d.category_options.length > 0 && !locked && (
          <>
            <label className="text-faint">Nhóm</label>
            <select
              className={input}
              aria-label="Nhóm sự kiện"
              defaultValue=""
              onChange={(e) => e.target.value && sendAction(messageId, block.id, "set_category", { draft_id: d.draft_id, category: e.target.value })}
            >
              <option value="" disabled>
                Chưa rõ nhóm — chọn để đặt tên và màu
              </option>
              {d.category_options.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </>
        )}
      </div>
      {multi && (
        <ul className="mt-2 rounded-md border border-line/70 px-2 py-1" data-testid="draft-events">
          {d.events!.map((e, i) => (
            <li key={i} className={"flex gap-2 py-0.5 text-[13px] " + (e.travel ? "text-faint" : "")}>
              <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full" style={{ background: e.color ?? "var(--brand)" }} />
              <span className="w-[92px] shrink-0 tabular-nums">{range(e)}</span>
              <span className="min-w-0 flex-1">{e.title}</span>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-0.5 text-[12px] text-faint">
        {d.color_name && (
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full" style={{ background: d.color }} /> {d.color_name}
          </span>
        )}
        {d.reminder_minutes != null && (
          <span className="inline-flex items-center gap-1">
            <Clock3 size={11} /> Nhắc trước {d.reminder_minutes} phút
          </span>
        )}
        {d.travel && (
          <span className="inline-flex items-center gap-1">
            <Car size={11} /> Đi {d.travel.minutes} phút{d.travel.back_minutes ? ` · về ${d.travel.back_minutes} phút` : ""}
            {d.travel.rough ? " (ước tính thô)" : ""}
          </span>
        )}
        {d.calendar && <span>Lịch: {d.calendar}</span>}
      </div>
      {!locked && <ActionBar block={block} messageId={messageId} extra={(a) => (a.style === "primary" ? { fields } : undefined)} />}
    </CardShell>
  );
}

export function ConflictWarningCard({ block, messageId }: CardProps) {
  const conflicts = (block.data.conflicts as CalEvent[]) ?? [];
  const ev = block.data.new_event as CalEvent | undefined;
  return (
    <CardShell accent="#FBBF24" block={block}>
      <div className="flex gap-2.5">
        <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-400" />
        <div className="min-w-0 flex-1">
          <div className="font-semibold">Trùng giờ</div>
          <div className="text-[13px] text-muted">
            {String(block.data.message ?? "")}
            {ev && (
              <>
                {" "}
                <b className="text-fg">{ev.title}</b> ({range(ev)}) trùng với:
              </>
            )}
          </div>
          <ul className="mt-1">
            {conflicts.map((c, i) => (
              <EventRow key={i} e={c} />
            ))}
          </ul>
          <ActionBar block={block} messageId={messageId} />
        </div>
      </div>
    </CardShell>
  );
}

type Slot = { id: string; label?: string; start: string; end: string; travel_before?: number; travel_after?: number; note?: string };

export function SlotOptionsCard({ block, accent, messageId }: CardProps) {
  const options = (block.data.options as Slot[]) ?? [];
  const chosen = block.data.chosen_id as string | undefined;
  const { run, busy } = useCardAction(block, messageId);
  const choose = block.actions.find((a) => a.id === "choose") ?? { id: "choose", label: "Chọn", payload: {}, style: "primary" as const };
  const locked = Boolean(block.meta?.state);
  return (
    <CardShell accent={accent} block={block}>
      <CardTitle right={<StateBadge state={block.meta?.state} />}>{String(block.data.title ?? "Chọn một khung giờ")}</CardTitle>
      <div className="space-y-1.5">
        {options.map((o, i) => (
          <button
            key={o.id}
            type="button"
            disabled={locked || busy === choose.id}
            onClick={() => run(choose, { option_id: o.id })}
            data-option={o.id}
            className={`flex w-full items-start gap-2.5 rounded-lg border px-3 py-2 text-left transition-colors ${
              chosen === o.id ? "border-brand bg-brand-soft" : "border-line bg-surface-2 hover:border-brand"
            } disabled:cursor-default`}
          >
            <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-brand/20 text-[11px] font-semibold text-brand">
              {i + 1}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-medium">
                {o.label ? `${o.label} · ` : ""}
                {dayTitle(o.start)} {hhmm(o.start)}–{hhmm(o.end)}
              </span>
              {(o.travel_before || o.travel_after || o.note) && (
                <span className="block text-[12px] text-faint">
                  {o.travel_before ? `Đi ${o.travel_before} phút trước` : ""}
                  {o.travel_before && o.travel_after ? " · " : ""}
                  {o.travel_after ? `về ${o.travel_after} phút sau` : ""}
                  {o.note ? `${o.travel_before || o.travel_after ? " · " : ""}${o.note}` : ""}
                </span>
              )}
            </span>
          </button>
        ))}
      </div>
      <ActionBar block={block} messageId={messageId} actions={block.actions.filter((a) => a.id !== "choose")} />
    </CardShell>
  );
}

export function EventCreatedCard({ block, messageId }: CardProps) {
  const d = block.data as CalEvent & { html_link?: string; calendar?: string; events?: CalEvent[] };
  return (
    <CardShell accent="#34D399" block={block}>
      <div className="flex gap-2.5">
        <CalendarCheck2 size={18} className="mt-0.5 shrink-0 text-emerald-400" />
        <div className="min-w-0 flex-1">
          <div className="font-semibold">Đã ghi vào lịch</div>
          <div className="text-[13px]">
            <b>{d.title}</b> · {dayTitle(d.start)} {range(d)}
            {d.calendar ? <span className="text-faint"> · {d.calendar}</span> : null}
          </div>
          {d.events && d.events.length > 1 && (
            <ul className="mt-1 text-[12.5px] text-muted">
              {d.events.map((e, i) => (
                <li key={i}>
                  <span className="tabular-nums">{range(e)}</span> · {e.title}
                </li>
              ))}
            </ul>
          )}
          {d.html_link && (
            <a href={d.html_link} target="_blank" rel="noreferrer" className="mt-1 inline-flex items-center gap-1 text-[13px] text-brand hover:underline">
              Mở trong Google Calendar <ExternalLink size={12} />
            </a>
          )}
          <ActionBar block={block} messageId={messageId} />
        </div>
      </div>
    </CardShell>
  );
}
