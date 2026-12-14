import clsx from "clsx";
import { Plus, SendHorizontal } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { activeMention, applyMention, filterBots } from "../lib/mentions";
import { useStore } from "../lib/store";
import { sendMessage } from "../lib/ws";
import { PlanetAvatar } from "./PlanetAvatar";

const LOBBY_SUGGESTIONS = ["@saturn lịch hôm nay", "@venus phim tối nay", "@jupiter phòng cuối tuần"];

export function Composer() {
  const roomId = useStore((s) => s.activeRoomId);
  const room = useStore((s) => s.rooms.find((r) => r.id === s.activeRoomId));
  const roomBot = useStore((s) => s.botById(room?.bot_module_id));
  const bots = useStore((s) => s.bots);
  const draftInsert = useStore((s) => s.draftInsert);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [caret, setCaret] = useState(0);
  const [hl, setHl] = useState(0);
  const [dismissed, setDismissed] = useState(false);
  const ta = useRef<HTMLTextAreaElement>(null);
  const text = drafts[roomId] ?? "";
  const setText = (t: string) => setDrafts((d) => ({ ...d, [roomId]: t }));

  const mentionable = useMemo(() => bots.filter((b) => b.has_room), [bots]);
  const mention = activeMention(text, caret);
  const options = mention && !dismissed ? filterBots(mentionable, mention.query) : [];
  const open = options.length > 0;

  useEffect(() => setHl(0), [mention?.query]);
  useEffect(() => ta.current?.focus(), [roomId]);

  // Vị trí con trỏ cần đặt sau khi value đổi — áp ĐỒNG BỘ trong layout effect (trước lần gõ phím kế tiếp).
  const pendingCaret = useRef<number | null>(null);
  const setTextAndCaret = (t: string, pos: number) => {
    pendingCaret.current = pos;
    setText(t);
    setCaret(pos);
  };

  // chip "chọn bot" của Mercury chèn "@handle " vào ô soạn
  useEffect(() => {
    if (!draftInsert || draftInsert.roomId !== roomId) return;
    const next = draftInsert.text + (drafts[roomId] ?? "").replace(/^@\S+\s*/, "");
    setTextAndCaret(next, next.length);
    ta.current?.focus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draftInsert?.nonce]);

  // tự giãn chiều cao + đặt con trỏ
  useLayoutEffect(() => {
    const el = ta.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
    if (pendingCaret.current !== null) {
      el.setSelectionRange(pendingCaret.current, pendingCaret.current);
      pendingCaret.current = null;
    }
  }, [text]);

  function pick(i: number) {
    if (!mention) return;
    const bot = options[i];
    const r = applyMention(text, mention.start, caret, bot.handle);
    setTextAndCaret(r.text, r.caret);
  }

  function submit(value = text) {
    const t = value.trim();
    if (!t) return;
    sendMessage(roomId, t);
    if (value === text) setText("");
    setDismissed(false);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (open) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setHl((h) => (h + 1) % options.length);
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setHl((h) => (h - 1 + options.length) % options.length);
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        pick(hl);
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        setDismissed(true);
        return;
      }
    }
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  }

  const chips = roomBot ? roomBot.quick_actions : LOBBY_SUGGESTIONS;
  const placeholder = roomBot ? `Nhắn cho ${roomBot.name}…` : "Nhắn @ để gọi bot…";

  return (
    <div className="shrink-0 px-4 pt-1.5 pb-3">
      <div className="relative">
        {open && (
          <div
            role="listbox"
            aria-label="Chọn bot"
            className="animate-pop-in absolute bottom-full left-0 mb-2 w-80 overflow-hidden rounded-xl border border-line bg-surface p-1 shadow-[var(--shadow)]"
          >
            <div className="px-2.5 pt-1.5 pb-1 text-[11px] font-semibold tracking-wide text-faint uppercase">Gọi bot</div>
            {options.map((b, i) => (
              <button
                key={b.module_id}
                type="button"
                role="option"
                aria-selected={i === hl}
                onMouseDown={(e) => {
                  e.preventDefault();
                  pick(i);
                }}
                onMouseEnter={() => setHl(i)}
                className={clsx("flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left", i === hl ? "bg-brand-soft" : "hover:bg-hover")}
              >
                <PlanetAvatar planet={b.avatar} color={b.color} icon={b.icon} size={28} />
                <span className="font-semibold" style={{ color: b.color }}>
                  {b.name}
                </span>
                <span className="text-[12px] text-faint">@{b.handle}</span>
                <span className="ml-auto truncate text-[12px] text-muted">{b.role}</span>
              </button>
            ))}
          </div>
        )}
        <div className="flex items-end gap-2 rounded-xl border border-line bg-surface px-2 py-1.5 focus-within:border-brand">
          <button
            type="button"
            disabled
            title="Đính kèm ảnh (giai đoạn sau)"
            aria-label="Đính kèm ảnh (giai đoạn sau)"
            className="grid h-8 w-8 shrink-0 cursor-not-allowed place-items-center rounded-lg text-faint opacity-60"
          >
            <Plus size={18} />
          </button>
          <textarea
            ref={ta}
            rows={1}
            value={text}
            placeholder={placeholder}
            aria-label="Soạn tin nhắn"
            onChange={(e) => {
              setText(e.target.value);
              setCaret(e.target.selectionStart);
              setDismissed(false);
            }}
            onSelect={(e) => setCaret(e.currentTarget.selectionStart)}
            onKeyDown={onKeyDown}
            className="max-h-[200px] min-h-8 flex-1 resize-none bg-transparent py-1.5 leading-5 outline-none placeholder:text-faint"
          />
          <button
            type="button"
            onClick={() => submit()}
            disabled={!text.trim()}
            aria-label="Gửi"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-brand text-white transition-opacity hover:bg-brand-strong disabled:opacity-40"
          >
            <SendHorizontal size={17} />
          </button>
        </div>
      </div>
      {chips.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5" aria-label="Thao tác nhanh">
          {chips.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => submit(c)}
              className="rounded-full border border-line px-3 py-1 text-[13px] text-muted transition-colors hover:border-brand hover:text-fg"
            >
              {c}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
