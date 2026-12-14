import clsx from "clsx";
import { Moon, Search, Settings, Sparkles, Sun, User } from "lucide-react";
import { useMemo, useState } from "react";
import { fold } from "../lib/mentions";
import { useStore } from "../lib/store";
import type { Room } from "../lib/types";
import { LogoMark } from "./Logo";
import { PlanetAvatar } from "./PlanetAvatar";

export const SIDEBAR_WIDTH = 232;
export const SIDEBAR_RAIL_WIDTH = 68;

/** Sidebar trái. `rail` = dải icon hẹp (cửa sổ < 960px): chỉ avatar, rê chuột hiện tên. */
export function Sidebar({ rail = false }: { rail?: boolean }) {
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
    if (!f || rail) return rooms;
    return rooms.filter((r) => {
      const bot = bots.find((b) => b.module_id === r.bot_module_id);
      return fold(r.name).includes(f) || (bot && fold(bot.role).includes(f));
    });
  }, [q, rooms, bots, rail]);

  const groups = filtered.filter((r) => r.kind === "group");
  const dms = filtered.filter((r) => r.kind === "dm");
  const themeLabel = theme === "dark" ? "Chuyển giao diện sáng" : "Chuyển giao diện tối";

  return (
    <aside
      className="relative flex h-full shrink-0 flex-col border-r border-line bg-sidebar"
      style={{ width: rail ? SIDEBAR_RAIL_WIDTH : SIDEBAR_WIDTH }}
      aria-label="Thanh bên"
      data-rail={rail ? "1" : "0"}
    >
      <div className="starfield pointer-events-none absolute inset-0" />
      <div className={clsx("relative flex items-center gap-2 pt-3.5 pb-2.5", rail ? "justify-center px-0" : "px-3.5")}>
        <LogoMark size={26} />
        {!rail && <span className="text-[15px] font-bold tracking-[0.14em]">ORBIT</span>}
        <span
          className={clsx("h-2 w-2 rounded-full", connected ? "bg-emerald-400" : "bg-amber-400", rail ? "absolute top-3 right-3" : "ml-auto")}
          title={connected ? "Đã kết nối" : "Đang kết nối lại…"}
        />
      </div>

      {!rail && (
        <div className="relative px-2.5 pb-1.5">
          <label className="flex items-center gap-2 rounded-lg border border-line bg-surface px-2.5 py-1 text-muted focus-within:border-brand">
            <Search size={14} />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Tìm…"
              className="w-full bg-transparent text-[13px] text-fg outline-none placeholder:text-faint"
              aria-label="Tìm phòng hoặc bot"
            />
          </label>
        </div>
      )}

      <nav className={clsx("relative flex-1 overflow-y-auto pb-2", rail ? "px-2" : "px-1.5")}>
        {groups.length > 0 && <SectionTitle rail={rail}>Nhóm</SectionTitle>}
        {groups.map((r) => (
          <RoomItem key={r.id} room={r} rail={rail} active={r.id === active} onClick={() => void selectRoom(r.id)} />
        ))}
        {dms.length > 0 && <SectionTitle rail={rail}>Trò chuyện riêng</SectionTitle>}
        {dms.map((r) => (
          <RoomItem key={r.id} room={r} rail={rail} active={r.id === active} onClick={() => void selectRoom(r.id)} />
        ))}
      </nav>

      <div className={clsx("relative flex items-center gap-1.5 border-t border-line py-2", rail ? "flex-col px-0" : "px-2.5")}>
        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-brand text-white" title="Bạn">
          <User size={15} />
        </span>
        {!rail && (
          <div className="min-w-0 flex-1">
            <div className="truncate text-[13px] leading-tight font-semibold">Bạn</div>
            <div className="truncate text-[11.5px] leading-tight text-faint">Trung tâm quỹ đạo</div>
          </div>
        )}
        <IconButton label="Cài đặt (do Terra quản lý)" onClick={() => void selectRoom("dm:system")}>
          <Settings size={16} />
        </IconButton>
        <IconButton label={themeLabel} onClick={() => setTheme(theme === "dark" ? "light" : "dark")} testId="theme-toggle">
          {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
        </IconButton>
      </div>
    </aside>
  );
}

function SectionTitle({ children, rail }: { children: React.ReactNode; rail: boolean }) {
  if (rail) return <div className="mx-auto my-2 h-px w-7 bg-line" role="separator" aria-label={String(children)} />;
  return <div className="px-2 pt-3 pb-1 text-[10.5px] font-semibold tracking-[0.08em] text-faint uppercase">{children}</div>;
}

function RoomItem({ room, active, rail, onClick }: { room: Room; active: boolean; rail: boolean; onClick: () => void }) {
  const bot = useStore((s) => s.botById(room.bot_module_id));
  const label = bot ? `${room.name} — ${bot.role}` : room.name;
  return (
    <button
      type="button"
      onClick={onClick}
      data-room={room.id}
      title={rail ? label : undefined}
      aria-label={rail ? label : undefined}
      aria-current={active ? "page" : undefined}
      className={clsx(
        "group relative mb-0.5 flex w-full items-center rounded-lg text-left transition-colors",
        rail ? "justify-center py-1.5" : "gap-2 px-1.5 py-1",
        active ? "bg-brand-soft text-fg" : "text-muted hover:bg-hover hover:text-fg",
      )}
    >
      {room.kind === "group" ? (
        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-surface-2 text-brand">
          <Sparkles size={15} />
        </span>
      ) : bot ? (
        <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={28} />
      ) : null}
      {!rail && (
        <span className="min-w-0 flex-1">
          <span className={clsx("block truncate text-[13.5px] leading-tight", (active || room.unread > 0) && "font-semibold text-fg")}>
            {room.name}
          </span>
          {bot && <span className="block truncate text-[11.5px] leading-tight text-faint">{bot.role}</span>}
        </span>
      )}
      {room.unread > 0 && !active && (
        <span
          className={clsx(
            "min-w-4.5 rounded-full bg-brand px-1 text-center text-[10.5px] font-semibold text-white",
            rail && "absolute top-0.5 right-1",
          )}
          aria-label={`${room.unread} chưa đọc`}
        >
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
        "grid h-7 w-7 shrink-0 place-items-center rounded-lg transition-colors",
        active ? "bg-brand-soft text-brand" : "text-muted hover:bg-hover hover:text-fg",
      )}
    >
      {children}
    </button>
  );
}
