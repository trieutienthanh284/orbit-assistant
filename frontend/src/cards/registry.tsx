import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import { useStore } from "../lib/store";
import { sourceStamp } from "../lib/time";
import type { Block } from "../lib/types";
import { Markdown } from "./markdown";

export type CardProps = { block: Block; messageId: number; accent: string };

/** Khung chung: rộng tối đa 640px, bo 12px, viền mảnh, viền trái 3px theo màu bot, footer nguồn. */
export function CardShell({ accent, block, children, bare = false }: { accent: string; block: Block; children: ReactNode; bare?: boolean }) {
  return (
    <div
      className="animate-pop-in max-w-[640px] overflow-hidden rounded-xl border border-line bg-surface"
      style={{ borderLeft: `3px solid ${accent}` }}
      data-block-type={block.type}
    >
      <div className={bare ? "" : "px-3.5 py-2.5"}>{children}</div>
      <SourceFooter block={block} />
    </div>
  );
}

export function SourceFooter({ block }: { block: Block }) {
  const sources = block.meta?.sources ?? [];
  if (!sources.length) return null;
  return (
    <div className="border-t border-line px-3.5 py-1.5 text-[12px] text-faint">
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

function TextCard({ block, accent }: CardProps) {
  return (
    <CardShell accent={accent} block={block}>
      <Markdown source={String(block.data.markdown ?? "")} />
    </CardShell>
  );
}

const NOTICE_STYLE = {
  info: { icon: Info, color: "#60A5FA" },
  success: { icon: CheckCircle2, color: "#34D399" },
  warning: { icon: AlertTriangle, color: "#FBBF24" },
  error: { icon: XCircle, color: "#F87171" },
} as const;

function NoticeCard({ block }: CardProps) {
  const level = (block.data.level as keyof typeof NOTICE_STYLE) ?? "info";
  const st = NOTICE_STYLE[level] ?? NOTICE_STYLE.info;
  const Icon = st.icon;
  return (
    <CardShell accent={st.color} block={block}>
      <div className="flex gap-2.5">
        <Icon size={18} color={st.color} className="mt-0.5 shrink-0" />
        <div>
          {typeof block.data.title === "string" && <div className="font-semibold">{block.data.title}</div>}
          <Markdown source={String(block.data.message ?? "")} />
        </div>
      </div>
    </CardShell>
  );
}

function BotChipsCard({ block, accent }: CardProps) {
  const insertDraft = useStore((s) => s.insertDraft);
  return (
    <CardShell accent={accent} block={block}>
      <div className="mb-2">{String(block.data.message ?? "")}</div>
      <div className="flex flex-wrap gap-1.5">
        {block.actions.map((a) => (
          <button
            key={a.id + a.label}
            type="button"
            onClick={() => insertDraft(`@${String(a.payload.handle ?? "")} `)}
            className="rounded-full border border-line bg-surface-2 px-3 py-1 text-[13px] transition-colors hover:border-brand hover:text-brand"
          >
            {a.label}
          </button>
        ))}
      </div>
    </CardShell>
  );
}

function FallbackCard({ block, accent }: CardProps) {
  return (
    <CardShell accent={accent} block={block}>
      <div className="text-[13px] text-muted">
        Card <code>{block.type}</code> sẽ có giao diện ở giai đoạn sau.
      </div>
    </CardShell>
  );
}

export const CARD_REGISTRY: Record<string, ComponentType<CardProps>> = {
  text: TextCard,
  notice: NoticeCard,
  bot_chips: BotChipsCard,
};

export function BlockView(props: CardProps) {
  const C = CARD_REGISTRY[props.block.type] ?? FallbackCard;
  return <C {...props} />;
}
