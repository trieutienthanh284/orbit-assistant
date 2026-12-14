import { CheckCircle2, ChevronDown, ChevronRight, ExternalLink, Globe, MapPin, ShieldQuestion } from "lucide-react";
import { useContext, useState } from "react";
import { api } from "../lib/api";
import { useStore } from "../lib/store";
import { hhmm, sourceStamp } from "../lib/time";
import type { Message } from "../lib/types";
import { Markdown } from "./markdown";
import { ActionBar, CardEnv, CardShell, CardTitle, StateBadge, type CardProps } from "./shell";

export function ApprovalRequestCard({ block, accent, messageId }: CardProps) {
  const d = block.data as { name: string; domain: string; purpose?: string; requester?: string; url?: string };
  return (
    <CardShell accent={accent} block={block}>
      <div className="flex gap-2.5">
        <ShieldQuestion size={18} className="mt-0.5 shrink-0 text-brand" />
        <div className="min-w-0 flex-1">
          <div>
            <b>{d.requester ?? "Một bot"}</b> muốn truy cập <b>{d.name}</b>{" "}
            <span className="text-faint">({d.domain})</span>
            {d.purpose ? <> để {d.purpose.charAt(0).toLowerCase() + d.purpose.slice(1)}.</> : "."}
          </div>
          <div className="mt-0.5 text-[12px] text-faint">Chỉ cần duyệt một lần. Có thể thu hồi bất cứ lúc nào: nhắn “@terra thu hồi {d.name}”.</div>
          <ActionBar block={block} messageId={messageId} />
        </div>
      </div>
    </CardShell>
  );
}

const HEALTH = { ok: "🟢", degraded: "🟡", broken: "🔴", unknown: "⚪" } as const;
const STATUS = { pending: "chờ duyệt", approved: "đã duyệt", denied: "đã từ chối", revoked: "đã thu hồi" } as const;

export function SourceStatusCard({ block, accent }: CardProps) {
  const items = (block.data.items as {
    id: string; name: string; module_id: string; status: keyof typeof STATUS; health: keyof typeof HEALTH;
    last_ok_at?: string | null; last_error_label?: string | null; url?: string;
  }[]) ?? [];
  return (
    <CardShell accent={accent} block={block}>
      <CardTitle>Nguồn dữ liệu</CardTitle>
      {items.length === 0 && <div className="text-[13px] text-muted">Chưa có nguồn nào.</div>}
      <ul className="divide-y divide-line/60 text-[13px]">
        {items.map((s) => (
          <li key={s.id} className="flex items-start gap-2 py-1.5" data-source={s.id}>
            <span title={s.health}>{HEALTH[s.health] ?? "⚪"}</span>
            <span className="min-w-0 flex-1">
              <span className="font-medium">{s.name}</span> <span className="text-faint">· {s.module_id} · {STATUS[s.status] ?? s.status}</span>
              {s.last_error_label && <span className="block text-[12px] text-red-400">Lỗi gần nhất: {s.last_error_label}</span>}
              {s.last_ok_at && <span className="block text-[12px] text-faint">Ổn lần cuối: {sourceStamp(s.last_ok_at)}</span>}
            </span>
            {s.url && <a href={s.url} target="_blank" rel="noreferrer" className="text-faint hover:text-brand" title="Mở trang"><Globe size={14} /></a>}
          </li>
        ))}
      </ul>
    </CardShell>
  );
}

export function ProfileConfirmCard({ block, accent, messageId }: CardProps) {
  const d = block.data as {
    title: string;
    changes: { key: string; label: string; old: string; new: string }[];
    place?: { display_name: string; lat: number; lon: number; osm_url: string; precision_label?: string };
    note?: string;
  };
  return (
    <CardShell accent={accent} block={block}>
      <CardTitle right={<StateBadge state={block.meta?.state} />}>{d.title}</CardTitle>
      {d.place && (
        <div className="mb-2 rounded-lg bg-surface-2 px-2.5 py-2 text-[13px]">
          <div className="flex items-start gap-1.5"><MapPin size={14} className="mt-0.5 shrink-0 text-brand" />{d.place.display_name}</div>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-3 pl-5 text-[12px] text-faint">
            <span className="tabular-nums">{d.place.lat.toFixed(5)}, {d.place.lon.toFixed(5)}</span>
            {d.place.precision_label && <span>Độ chính xác: {d.place.precision_label}</span>}
            <a href={d.place.osm_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-brand hover:underline">
              Xem trên OpenStreetMap <ExternalLink size={11} />
            </a>
          </div>
        </div>
      )}
      <table className="w-full text-[13px]">
        <tbody>
          {d.changes.filter((c) => !["home.lat", "home.lon", "home.precision"].includes(c.key) || !d.place).map((c) => (
            <tr key={c.key}>
              <td className="py-0.5 pr-3 align-top text-faint whitespace-nowrap">{c.label}</td>
              <td className="py-0.5">
                {c.old !== "—" && c.old !== c.new && <span className="mr-1.5 text-faint line-through">{c.old}</span>}
                <span className="font-medium">{c.new}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {d.note && <div className="mt-1.5 text-[12px] text-amber-400">{d.note}</div>}
      <ActionBar block={block} messageId={messageId} />
    </CardShell>
  );
}

/** Task đã chốt: một dòng; bấm để tải lại tin nhắn cũ từ DB (lazy). */
export function TaskSummaryCard({ block }: CardProps) {
  const d = block.data as { task_id: string; summary: string; message_count?: number };
  const { preview } = useContext(CardEnv);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Message[] | null>(null);
  const toggle = async () => {
    if (!open && items === null && !preview) setItems((await api.taskMessages(d.task_id)).messages);
    setOpen(!open);
  };
  return (
    <div className="max-w-[640px]" data-block-type="task_summary">
      <button type="button" onClick={() => void toggle()}
        className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-[13px] text-muted transition-colors hover:border-brand hover:text-fg"
        aria-expanded={open} data-testid="task-summary">
        <CheckCircle2 size={14} className="shrink-0 text-emerald-400" />
        <span className="truncate">Đã chốt: {d.summary}</span>
        {d.message_count ? <span className="shrink-0 text-faint">· {d.message_count} tin</span> : null}
        {open ? <ChevronDown size={14} className="shrink-0" /> : <ChevronRight size={14} className="shrink-0" />}
      </button>
      {open && (
        <div className="mt-1.5 space-y-1.5 border-l-2 border-line pl-3" data-testid="task-history">
          {(items ?? []).map((m) => <ArchivedLine key={m.id} m={m} />)}
          {items?.length === 0 && <div className="text-[12px] text-faint">Không còn tin nào.</div>}
        </div>
      )}
    </div>
  );
}

function ArchivedLine({ m }: { m: Message }) {
  const bot = useStore((s) => s.botById(m.sender_module_id));
  if (m.sender_kind === "user") {
    return <div className="text-[13px]"><span className="text-faint">{hhmm(m.created_at)} Bạn:</span> {m.text}</div>;
  }
  return (
    <div className="text-[13px]">
      <span className="text-faint">{hhmm(m.created_at)} </span>
      <span style={{ color: bot?.color }}>{bot?.name ?? "Hệ thống"}:</span>{" "}
      {m.text}
      {m.blocks.map((b) =>
        b.type === "text" ? <Markdown key={b.id} source={String(b.data.markdown ?? "")} /> :
          <span key={b.id} className="text-faint">[{String(b.data.summary ?? b.data.title ?? b.type)}] </span>,
      )}
    </div>
  );
}
