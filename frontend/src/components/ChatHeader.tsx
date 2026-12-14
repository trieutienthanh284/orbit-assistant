import { Hash, PanelRight, Users } from "lucide-react";
import { useStore } from "../lib/store";
import { PlanetAvatar } from "./PlanetAvatar";
import { IconButton } from "./Sidebar";

export function ChatHeader({ panelInline }: { panelInline: boolean }) {
  const room = useStore((s) => s.rooms.find((r) => r.id === s.activeRoomId));
  const bot = useStore((s) => s.botById(room?.bot_module_id));
  const botCount = useStore((s) => s.bots.length);
  const panelShown = useStore((s) => (panelInline ? s.panelOpen : s.panelOverlay));
  const togglePanel = useStore((s) => s.togglePanel);

  return (
    <header className="flex h-12 shrink-0 items-center gap-2.5 border-b border-line px-4">
      {bot ? (
        <>
          <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={26} badge={false} />
          <div className="min-w-0">
            <div className="truncate text-[14px] leading-tight font-semibold" style={{ color: bot.color }}>
              {bot.name}
            </div>
            <div className="truncate text-[11.5px] leading-tight text-faint">{bot.role}</div>
          </div>
        </>
      ) : (
        <>
          <Hash size={17} className="text-faint" />
          <h1 className="truncate text-[14.5px] font-semibold">{room?.name ?? "…"}</h1>
          <span className="ml-1 flex items-center gap-1 text-[13px] text-faint" title={`${botCount} bot trong nhóm`}>
            <Users size={14} /> {botCount}
          </span>
        </>
      )}
      <div className="ml-auto flex items-center gap-1">
        <IconButton label={panelShown ? "Ẩn panel" : "Hiện panel"} onClick={() => togglePanel(panelInline)} active={panelShown} testId="panel-toggle">
          <PanelRight size={17} />
        </IconButton>
      </div>
    </header>
  );
}
