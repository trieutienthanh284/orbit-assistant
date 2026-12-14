import clsx from "clsx";
import { memo } from "react";
import { BlockView } from "../cards/registry";
import { renderInline } from "../cards/markdown";
import { useStore } from "../lib/store";
import { dayLabel, hhmm, sameDay, toDate } from "../lib/time";
import type { Message } from "../lib/types";
import { PlanetAvatar } from "./PlanetAvatar";

const GROUP_GAP_MS = 5 * 60_000;

function isContinuation(m: Message, prev?: Message) {
  if (!prev || !sameDay(prev.created_at, m.created_at)) return false;
  if (prev.sender_kind !== m.sender_kind || prev.sender_module_id !== m.sender_module_id) return false;
  return toDate(m.created_at).getTime() - toDate(prev.created_at).getTime() < GROUP_GAP_MS;
}

export const MessageItem = memo(function MessageItem({ message: m, prev }: { message: Message; prev?: Message }) {
  const showDay = !prev || !sameDay(prev.created_at, m.created_at);
  const cont = !showDay && isContinuation(m, prev);
  return (
    <div className="px-4" data-message-id={m.id}>
      {showDay && <DaySeparator iso={m.created_at} />}
      {m.sender_kind === "user" ? (
        <UserMessage m={m} cont={cont} />
      ) : m.sender_kind === "system" && !m.blocks.length ? (
        <SystemLine m={m} />
      ) : (
        <BotMessage m={m} cont={cont} />
      )}
    </div>
  );
});

function DaySeparator({ iso }: { iso: string }) {
  return (
    <div className="my-4 flex items-center gap-3 text-[12px] font-medium text-faint" role="separator">
      <div className="h-px flex-1 bg-line" />
      {dayLabel(iso)}
      <div className="h-px flex-1 bg-line" />
    </div>
  );
}

function highlightMentions(text: string) {
  const parts = text.split(/(@[A-Za-z][\w-]*)/g);
  return parts.map((p, i) =>
    p.startsWith("@") ? (
      <span key={i} className="rounded bg-white/15 px-0.5 font-semibold">
        {p}
      </span>
    ) : (
      p
    ),
  );
}

function UserMessage({ m, cont }: { m: Message; cont: boolean }) {
  return (
    <div className={clsx("animate-msg-in flex flex-col items-end", cont ? "mt-1" : "mt-4")}>
      {!cont && <div className="mb-1 text-[12px] text-faint">{hhmm(m.created_at)}</div>}
      <div
        className={clsx(
          "max-w-[min(640px,80%)] rounded-2xl rounded-br-md bg-brand px-3.5 py-2 whitespace-pre-wrap break-words text-white shadow-sm",
          m.pending && "opacity-70",
        )}
        data-testid="user-bubble"
      >
        {highlightMentions(m.text)}
      </div>
    </div>
  );
}

function BotMessage({ m, cont }: { m: Message; cont: boolean }) {
  const bot = useStore((s) => s.botById(m.sender_module_id));
  const name = bot?.name ?? "Orbit";
  const color = bot?.color ?? "var(--brand)";
  return (
    <div className={clsx("animate-msg-in flex gap-3", cont ? "mt-1.5" : "mt-4")} data-testid="bot-message" data-bot={m.sender_module_id ?? ""}>
      <div className="w-9 shrink-0">
        {!cont && bot && <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={36} />}
      </div>
      <div className="min-w-0 flex-1">
        {!cont && (
          <div className="mb-1 flex items-baseline gap-2">
            <span className="font-semibold" style={{ color }}>
              {name}
            </span>
            <span className="text-[12px] text-faint">{hhmm(m.created_at)}</span>
          </div>
        )}
        {m.text && <div className="mb-1.5 whitespace-pre-wrap">{renderInline(m.text)}</div>}
        <div className="space-y-2">
          {m.blocks.map((b) => (
            <BlockView key={b.id} block={b} messageId={m.id} accent={color} />
          ))}
        </div>
      </div>
    </div>
  );
}

function SystemLine({ m }: { m: Message }) {
  return (
    <div className="my-2 text-center text-[12px] text-faint" data-testid="system-line">
      {m.text}
    </div>
  );
}
