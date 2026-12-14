import { AlertTriangle, CheckCircle2, Circle, Info, XCircle } from "lucide-react";
import { useContext } from "react";
import { useStore } from "../lib/store";
import { sendMessage } from "../lib/ws";
import { Markdown } from "./markdown";
import { ActionBar, CardEnv, CardShell, type CardProps } from "./shell";

export function TextCard({ block, accent, messageId }: CardProps) {
  return (
    <CardShell accent={accent} block={block}>
      <Markdown source={String(block.data.markdown ?? "")} />
      <ActionBar block={block} messageId={messageId} />
    </CardShell>
  );
}

const NOTICE_STYLE = {
  info: { icon: Info, color: "#60A5FA" },
  success: { icon: CheckCircle2, color: "#34D399" },
  warning: { icon: AlertTriangle, color: "#FBBF24" },
  error: { icon: XCircle, color: "#F87171" },
} as const;

type CheckItem = { label: string; ok: boolean };

export function NoticeCard({ block, messageId }: CardProps) {
  const level = (block.data.level as keyof typeof NOTICE_STYLE) ?? "info";
  const st = NOTICE_STYLE[level] ?? NOTICE_STYLE.info;
  const Icon = st.icon;
  const items = Array.isArray(block.data.items) ? (block.data.items as CheckItem[]) : [];
  return (
    <CardShell accent={st.color} block={block}>
      <div className="flex gap-2.5">
        <Icon size={18} color={st.color} className="mt-0.5 shrink-0" />
        <div className="min-w-0 flex-1">
          {typeof block.data.title === "string" && <div className="font-semibold">{block.data.title}</div>}
          <Markdown source={String(block.data.message ?? "")} />
          {items.length > 0 && (
            <ul className="mt-1.5 space-y-1 text-[13px]" data-testid="checklist">
              {items.map((it) => (
                <li key={it.label} className="flex items-start gap-1.5">
                  {it.ok ? (
                    <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-emerald-400" />
                  ) : (
                    <Circle size={15} className="mt-0.5 shrink-0 text-faint" />
                  )}
                  <span className={it.ok ? "text-muted" : ""}>{it.label}</span>
                </li>
              ))}
            </ul>
          )}
          <ActionBar block={block} messageId={messageId} />
        </div>
      </div>
    </CardShell>
  );
}

/** Chip chọn bot (Mercury) hoặc chip trả lời nhanh (`data.mode = "reply"`, do `turn.ask()` tạo). */
export function BotChipsCard({ block, accent }: CardProps) {
  const insertDraft = useStore((s) => s.insertDraft);
  const roomId = useStore((s) => s.activeRoomId);
  const { preview } = useContext(CardEnv);
  const reply = block.data.mode === "reply";
  return (
    <CardShell accent={accent} block={block}>
      <div className="mb-2">{String(block.data.message ?? "")}</div>
      <div className="flex flex-wrap gap-1.5">
        {block.actions.map((a) => (
          <button
            key={a.id + a.label}
            type="button"
            onClick={() => {
              if (preview) return;
              if (reply) sendMessage(roomId, String(a.payload.text ?? a.label));
              else insertDraft(`@${String(a.payload.handle ?? "")} `);
            }}
            className="rounded-full border border-line bg-surface-2 px-3 py-1 text-[13px] transition-colors hover:border-brand hover:text-brand"
          >
            {a.label}
          </button>
        ))}
      </div>
    </CardShell>
  );
}

export function FallbackCard({ block, accent }: CardProps) {
  return (
    <CardShell accent={accent} block={block}>
      <div className="text-[13px] text-muted">
        Chưa có giao diện cho card <code>{block.type}</code>.
      </div>
    </CardShell>
  );
}
