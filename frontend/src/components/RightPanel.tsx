import { CalendarDays, CircleDot, Clock3, Inbox, X } from "lucide-react";
import type { ReactNode } from "react";
import { useStore } from "../lib/store";
import { hhmm, shortDayLabel } from "../lib/time";
import { PlanetAvatar } from "./PlanetAvatar";

const HEALTH = { ok: "🟢", degraded: "🟡", broken: "🔴", unknown: "⚪" } as const;

export const PANEL_WIDTH = 288;

export function RightPanel({ overlay = false }: { overlay?: boolean }) {
  const panel = useStore((s) => s.panel);
  const room = useStore((s) => s.rooms.find((r) => r.id === s.activeRoomId));
  const bot = useStore((s) => s.botById(room?.bot_module_id));
  const today = shortDayLabel(new Date());
  const closeOverlay = useStore((s) => s.closeOverlay);

  return (
    <aside
      className="flex h-full shrink-0 flex-col overflow-y-auto border-l border-line bg-sidebar"
      style={{ width: PANEL_WIDTH }}
      aria-label="Panel thông tin"
      data-testid="right-panel"
      data-overlay={overlay ? "1" : "0"}
    >
      {overlay && (
        <div className="flex h-12 shrink-0 items-center justify-between border-b border-line px-4">
          <span className="text-[13px] font-semibold">Thông tin</span>
          <button type="button" onClick={closeOverlay} aria-label="Đóng panel" className="grid h-7 w-7 place-items-center rounded-lg text-muted hover:bg-hover hover:text-fg">
            <X size={16} />
          </button>
        </div>
      )}
      {bot && (
        <div className="border-b border-line px-4 py-3">
          <div className="flex items-center gap-3">
            <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={38} />
            <div>
              <div className="font-semibold" style={{ color: bot.color }}>
                {bot.name}
              </div>
              <div className="text-[12px] text-faint">
                @{bot.handle} · {bot.role}
              </div>
            </div>
          </div>
          <p className="mt-2.5 text-[13px] text-muted">{bot.intro}</p>
        </div>
      )}

      <Section icon={<CalendarDays size={14} />} title={`Hôm nay · ${today}`}>
        {panel?.today.length ? (
          panel.today.map((e) => (
            <Row key={e.id} lead={e.all_day ? "Cả ngày" : hhmm(e.start)}>
              {e.title}
            </Row>
          ))
        ) : (
          <Empty>{panel?.calendar_connected ? "Hôm nay trống lịch." : "Chưa kết nối Google Calendar — Saturn sẽ hiện lịch ở đây."}</Empty>
        )}
      </Section>

      <Section icon={<Clock3 size={14} />} title="Sắp tới (7 ngày)">
        {panel?.upcoming.length ? (
          panel.upcoming.map((e) => (
            <Row key={e.id} lead={`${shortDayLabel(new Date(e.start))} ${e.all_day ? "" : hhmm(e.start)}`.trim()}>
              {e.title}
            </Row>
          ))
        ) : (
          <Empty>Chưa có sự kiện.</Empty>
        )}
      </Section>

      <Section icon={<Inbox size={14} />} title={`Chờ xử lý (${panel?.pending.length ?? 0})`}>
        {panel?.pending.length ? panel.pending.map((p) => <Row key={p.id}>• {p.label}</Row>) : <Empty>Không có việc chờ.</Empty>}
      </Section>

      <Section icon={<CircleDot size={14} />} title="Nguồn dữ liệu">
        {panel?.sources.length ? (
          panel.sources.map((s) => (
            <Row key={s.id}>
              {HEALTH[s.health]} {s.name}
            </Row>
          ))
        ) : (
          <Empty>Chưa có nguồn nào được duyệt.</Empty>
        )}
      </Section>
    </aside>
  );
}

function Section({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <section className="border-b border-line px-4 py-3">
      <h2 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.08em] text-faint uppercase">
        {icon}
        {title}
      </h2>
      <div className="space-y-1">{children}</div>
    </section>
  );
}

function Row({ lead, children }: { lead?: string; children: ReactNode }) {
  return (
    <div className="flex gap-2 rounded-md px-1.5 py-1 text-[13px] hover:bg-hover">
      {lead && <span className="w-11 shrink-0 text-faint tabular-nums">{lead}</span>}
      <span className="min-w-0 truncate">{children}</span>
    </div>
  );
}

function Empty({ children }: { children: ReactNode }) {
  return <div className="px-1.5 text-[13px] text-faint">{children}</div>;
}
