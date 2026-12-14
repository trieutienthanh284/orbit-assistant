import { Hash, PanelRight, Users } from "lucide-react";
import { useStore } from "../lib/store";
import { PlanetAvatar } from "./PlanetAvatar";
import { IconButton } from "./Sidebar";

export function ChatHeader() {
  const room = useStore((s) => s.rooms.find((r) => r.id === s.activeRoomId));
  const bot = useStore((s) => s.botById(room?.bot_module_id));
  const botCount = useStore((s) => s.bots.length);
  const panelOpen = useStore((s) => s.panelOpen);
  const togglePanel = useStore((s) => s.togglePanel);

  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line px-5">
      {bot ? (
        <>
          <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={30} />
          <div className="min-w-0">
            <div className="truncate font-semibold" style={{ color: bot.color }}>
              {bot.name}
            </div>
            <div className="truncate text-[12px] text-faint">{bot.role}</div>
          </div>
        </>
      ) : (
        <>
          <Hash size={18} className="text-faint" />
          <h1 className="truncate text-[15px] font-semibold">{room?.name ?? "…"}</h1>
          <span className="ml-1 flex items-center gap-1 text-[13px] text-faint" title={`${botCount} bot trong nhóm`}>
            <Users size={14} /> {botCount}
          </span>
        </>
      )}
      <div className="ml-auto flex items-center gap-1">
        <IconButton label={panelOpen ? "Ẩn panel" : "Hiện panel"} onClick={togglePanel} active={panelOpen} testId="panel-toggle">
          <PanelRight size={18} />
        </IconButton>
      </div>
    </header>
  );
}
