import clsx from "clsx";
import { Moon, Search, Settings, Sparkles, Sun, User } from "lucide-react";
import { useMemo, useState } from "react";
import { fold } from "../lib/mentions";
import { useStore } from "../lib/store";
import type { Room } from "../lib/types";
import { LogoMark } from "./Logo";
import { PlanetAvatar } from "./PlanetAvatar";

export function Sidebar() {
  const rooms = useStore((s) => s.rooms);
  const bots = useStore((s) => s.bots);
  const active = useStore((s) => s.activeRoomId);
  const selectRoom = useStore((s) => s.selectRoom);
  const theme = useStore((s) => s.prefs.theme);
  const setTheme = useStore((s) => s.setTheme);
  const connected = useStore((s) => s.connected);
  const [q, setQ] = useState("");

  const filtered = useMemo(() => {
    const f = fold(q.trim());
    if (!f) return rooms;
    return rooms.filter((r) => {
      const bot = bots.find((b) => b.module_id === r.bot_module_id);
      return fold(r.name).includes(f) || (bot && fold(bot.role).includes(f));
    });
  }, [q, rooms, bots]);

  const groups = filtered.filter((r) => r.kind === "group");
  const dms = filtered.filter((r) => r.kind === "dm");

  return (
    <aside className="relative flex h-full w-[264px] shrink-0 flex-col border-r border-line bg-sidebar" aria-label="Thanh bên">
      <div className="starfield pointer-events-none absolute inset-0" />
      <div className="relative flex items-center gap-2.5 px-4 pt-4 pb-3">
        <LogoMark size={30} />
        <span className="text-[17px] font-bold tracking-[0.14em]">ORBIT</span>
        <span
          className={clsx("ml-auto h-2 w-2 rounded-full", connected ? "bg-emerald-400" : "bg-amber-400")}
          title={connected ? "Đã kết nối" : "Đang kết nối lại…"}
        />
      </div>

      <div className="relative px-3 pb-2">
        <label className="flex items-center gap-2 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-muted focus-within:border-brand">
          <Search size={15} />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Tìm…"
            className="w-full bg-transparent text-[13px] text-fg outline-none placeholder:text-faint"
            aria-label="Tìm phòng hoặc bot"
          />
        </label>
      </div>

      <nav className="relative flex-1 overflow-y-auto px-2 pb-3">
        {groups.length > 0 && <SectionTitle>Nhóm</SectionTitle>}
        {groups.map((r) => (
          <RoomItem key={r.id} room={r} active={r.id === active} onClick={() => void selectRoom(r.id)} />
        ))}
        {dms.length > 0 && <SectionTitle>Trò chuyện riêng</SectionTitle>}
        {dms.map((r) => (
          <RoomItem key={r.id} room={r} active={r.id === active} onClick={() => void selectRoom(r.id)} />
        ))}
      </nav>

      <div className="relative flex items-center gap-2 border-t border-line px-3 py-2.5">
        <span className="grid h-8 w-8 place-items-center rounded-full bg-brand text-white">
          <User size={16} />
        </span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[13px] font-semibold">Bạn</div>
          <div className="text-[12px] text-faint">Trung tâm quỹ đạo</div>
        </div>
        <IconButton label="Cài đặt (do Terra quản lý)" onClick={() => void selectRoom("dm:system")}>
          <Settings size={17} />
        </IconButton>
        <IconButton
          label={theme === "dark" ? "Chuyển giao diện sáng" : "Chuyển giao diện tối"}
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          testId="theme-toggle"
        >
          {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
        </IconButton>
      </div>
    </aside>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return <div className="px-2 pt-4 pb-1.5 text-[11px] font-semibold tracking-[0.08em] text-faint uppercase">{children}</div>;
}

function RoomItem({ room, active, onClick }: { room: Room; active: boolean; onClick: () => void }) {
  const bot = useStore((s) => s.botById(room.bot_module_id));
  return (
    <button
      type="button"
      onClick={onClick}
      data-room={room.id}
      aria-current={active ? "page" : undefined}
      className={clsx(
        "group mb-0.5 flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left transition-colors",
        active ? "bg-brand-soft text-fg" : "text-muted hover:bg-hover hover:text-fg",
      )}
    >
      {room.kind === "group" ? (
        <span className="grid h-8 w-8 place-items-center rounded-full bg-surface-2 text-brand">
          <Sparkles size={16} />
        </span>
      ) : bot ? (
        <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={32} />
      ) : null}
      <span className="min-w-0 flex-1">
        <span className={clsx("block truncate text-[14px]", (active || room.unread > 0) && "font-semibold text-fg")}>{room.name}</span>
        {bot && <span className="block truncate text-[12px] text-faint">{bot.role}</span>}
      </span>
      {room.unread > 0 && !active && (
        <span className="min-w-5 rounded-full bg-brand px-1.5 text-center text-[11px] font-semibold text-white" aria-label={`${room.unread} chưa đọc`}>
          {room.unread > 99 ? "99+" : room.unread}
        </span>
      )}
    </button>
  );
}

export function IconButton({
  label,
  onClick,
  children,
  active,
  testId,
}: {
  label: string;
  onClick?: () => void;
  children: React.ReactNode;
  active?: boolean;
  testId?: string;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      data-testid={testId}
      className={clsx(
        "grid h-8 w-8 place-items-center rounded-lg transition-colors",
        active ? "bg-brand-soft text-brand" : "text-muted hover:bg-hover hover:text-fg",
      )}
    >
      {children}
    </button>
  );
}
