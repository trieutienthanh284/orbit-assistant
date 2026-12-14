import clsx from "clsx";
import { Loader2 } from "lucide-react";
import { createContext, useContext, useState, type ReactNode } from "react";
import { sourceStamp } from "../lib/time";
import type { Block, BlockAction } from "../lib/types";
import { sendAction } from "../lib/ws";

export type CardProps = { block: Block; messageId: number; accent: string };

/** preview = trang mẫu /#/cards: nút không gửi lên server. */
export const CardEnv = createContext<{ preview: boolean }>({ preview: false });

/** Khung chung: rộng tối đa 640px, bo 12px, viền mảnh, viền trái 3px theo màu bot, footer nguồn. */
export function CardShell({
  accent,
  block,
  children,
  bare = false,
  footer,
}: {
  accent: string;
  block: Block;
  children: ReactNode;
  bare?: boolean;
  footer?: ReactNode;
}) {
  return (
    <div
      className="animate-pop-in max-w-[640px] overflow-hidden rounded-xl border border-line bg-surface"
      style={{ borderLeft: `3px solid ${accent}` }}
      data-block-type={block.type}
      data-state={block.meta?.state ?? undefined}
    >
      <div className={bare ? "" : "px-3.5 py-2.5"}>{children}</div>
      {footer}
      <SourceFooter block={block} />
    </div>
  );
}

export function SourceFooter({ block }: { block: Block }) {
  const sources = block.meta?.sources ?? [];
  if (!sources.length) return null;
  return (
    <div className="border-t border-line px-3.5 py-1.5 text-[12px] text-faint" data-testid="source-footer">
      Nguồn:{" "}
      {sources.map((s, i) => (
        <span key={i}>
          {i > 0 && " · "}
          {s.url ? (
            <a href={s.url} target="_blank" rel="noreferrer" className="hover:underline">
              {s.name}
            </a>
          ) : (
            s.name
          )}{" "}
          · lấy lúc {sourceStamp(s.fetched_at)}
        </span>
      ))}
    </div>
  );
}

const STATE_LABEL: Record<string, { label: string; tone: "ok" | "muted" | "warn" }> = {
  approved: { label: "Đã duyệt", tone: "ok" },
  denied: { label: "Đã từ chối", tone: "muted" },
  confirmed: { label: "Đã xác nhận", tone: "ok" },
  cancelled: { label: "Đã huỷ", tone: "muted" },
  manual: { label: "Chờ nhập tọa độ", tone: "warn" },
  disabled: { label: "Đã tạm tắt nguồn", tone: "muted" },
  resolved: { label: "Đã hoạt động lại", tone: "ok" },
  expired: { label: "Hết hạn", tone: "muted" },
  undone: { label: "Đã hoàn tác", tone: "muted" },
  chosen: { label: "Đã chọn", tone: "ok" },
};

export function StateBadge({ state }: { state?: string | null }) {
  if (!state) return null;
  const st = STATE_LABEL[state] ?? { label: state, tone: "muted" as const };
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full px-2 py-0.5 text-[11.5px] font-medium",
        st.tone === "ok" && "bg-emerald-500/15 text-emerald-400",
        st.tone === "warn" && "bg-amber-500/15 text-amber-400",
        st.tone === "muted" && "bg-surface-2 text-faint",
      )}
      data-testid="card-state"
    >
      {st.label}
    </span>
  );
}

/** Gửi một nút của card. Nút "Mở trang" (payload.url) mở link ngoài, không gọi server. */
export function useCardAction(block: Block, messageId: number) {
  const { preview } = useContext(CardEnv);
  const [busy, setBusy] = useState<string | null>(null);
  const run = (a: BlockAction, extra?: Record<string, unknown>) => {
    const url = typeof a.payload?.url === "string" ? a.payload.url : null;
    if (url && (a.style === "link" || a.id === "open_url")) {
      window.open(url, "_blank", "noopener");
      return;
    }
    if (preview || messageId <= 0) return;
    setBusy(a.id);
    sendAction(messageId, block.id, a.id, { ...a.payload, ...(extra ?? {}) });
    window.setTimeout(() => setBusy(null), 8000);
  };
  return { run, busy };
}

export function ActionBar({
  block,
  messageId,
  actions,
  extra,
}: {
  block: Block;
  messageId: number;
  actions?: BlockAction[];
  extra?: (a: BlockAction) => Record<string, unknown> | undefined;
}) {
  const { run, busy } = useCardAction(block, messageId);
  const list = actions ?? block.actions;
  const done = Boolean(block.meta?.state);
  if (!list.length && !done) return null;
  return (
    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
      {!done &&
        list.map((a) => (
          <ActionButton key={a.id + a.label} action={a} busy={busy === a.id} onClick={() => run(a, extra?.(a))} />
        ))}
      <StateBadge state={block.meta?.state} />
    </div>
  );
}

export function ActionButton({ action: a, busy, onClick }: { action: BlockAction; busy?: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      data-action={a.id}
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-lg px-3 py-1 text-[13px] font-medium transition-colors disabled:opacity-60",
        a.style === "primary" && "bg-brand text-white hover:bg-brand/90",
        a.style === "secondary" && "border border-line bg-surface-2 text-fg hover:border-brand hover:text-brand",
        a.style === "danger" && "border border-red-500/40 text-red-400 hover:bg-red-500/10",
        a.style === "link" && "text-brand hover:underline",
      )}
    >
      {busy && <Loader2 size={13} className="animate-spin" />}
      {a.label}
    </button>
  );
}

export function CardTitle({ children, right }: { children: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-1.5 flex items-center gap-2">
      <div className="min-w-0 flex-1 truncate font-semibold">{children}</div>
      {right}
    </div>
  );
}

export const vnd = (n: unknown) =>
  typeof n === "number" ? `${n.toLocaleString("vi-VN").replace(/,/g, ".")}đ` : "—";
