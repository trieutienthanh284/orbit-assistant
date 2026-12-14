import { useCallback, useMemo, useRef } from "react";
import { Virtuoso, type VirtuosoHandle } from "react-virtuoso";
import { useStore } from "../lib/store";
import type { Message } from "../lib/types";
import { MessageItem } from "./MessageItem";
import { PlanetAvatar } from "./PlanetAvatar";

const START_INDEX = 1_000_000;
const NO_TYPING: string[] = []; // hằng: selector zustand phải trả giá trị ổn định

export function MessageList() {
  const roomId = useStore((s) => s.activeRoomId);
  const room = useStore((s) => s.messages[s.activeRoomId]);
  const loadOlder = useStore((s) => s.loadOlder);
  const items = room?.items ?? [];
  const ref = useRef<VirtuosoHandle>(null);
  // Mốc: id tin đầu tiên của trang tải đầu. firstItemIndex giảm đúng bằng số tin cũ đã nạp thêm,
  // tính đồng bộ với items để Virtuoso giữ nguyên vị trí cuộn khi chèn tin cũ lên đầu.
  const anchors = useRef<Record<string, number>>({});
  if (room?.loaded && anchors.current[roomId] === undefined) {
    anchors.current[roomId] = items.find((m) => m.id > 0)?.id ?? Number.MAX_SAFE_INTEGER;
  }
  const anchor = anchors.current[roomId] ?? Number.MAX_SAFE_INTEGER;
  const olderCount = useMemo(() => items.filter((m) => m.id > 0 && m.id < anchor).length, [items, anchor]);
  const firstIndex = START_INDEX - olderCount;

  const startReached = useCallback(() => {
    void loadOlder(roomId);
  }, [loadOlder, roomId]);

  if (!room?.loaded) {
    return <div className="flex-1" aria-busy="true" />;
  }

  if (items.length === 0) {
    return <EmptyRoom />;
  }

  return (
    <Virtuoso
      key={roomId}
      ref={ref}
      className="flex-1"
      data={items}
      firstItemIndex={firstIndex}
      initialTopMostItemIndex={items.length - 1}
      startReached={startReached}
      followOutput={(atBottom) => (atBottom ? "smooth" : false)}
      alignToBottom
      increaseViewportBy={{ top: 400, bottom: 200 }}
      computeItemKey={(_, m) => m.client_msg_id ?? String(m.id)}
      itemContent={(index, m) => <MessageItem message={m} prev={items[index - firstIndex - 1] as Message | undefined} />}
      components={{ Header: () => <ListHeader loading={room.loading} hasMore={room.hasMore} />, Footer: TypingFooter }}
    />
  );
}

function ListHeader({ loading, hasMore }: { loading: boolean; hasMore: boolean }) {
  return (
    <div className="py-3 text-center text-[12px] text-faint">
      {loading ? "Đang tải tin cũ…" : hasMore ? "" : "Bắt đầu cuộc trò chuyện"}
    </div>
  );
}

function TypingFooter() {
  const roomId = useStore((s) => s.activeRoomId);
  const typing = useStore((s) => s.typing[roomId] ?? NO_TYPING);
  const bots = useStore((s) => s.bots);
  if (!typing.length) return <div className="h-4" />;
  return (
    <div className="space-y-3 px-4 pt-1 pb-4">
      {typing.map((id) => {
        const bot = bots.find((b) => b.module_id === id);
        if (!bot) return null;
        return (
          <div key={id} className="flex gap-3" data-testid="typing">
            <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={36} />
            <div className="flex-1">
              <div className="text-[13px] text-muted">
                <span className="font-semibold" style={{ color: bot.color }}>
                  {bot.name}
                </span>{" "}
                đang xử lý…
              </div>
              <div className="mt-1.5 max-w-[420px] space-y-1.5">
                <div className="skeleton h-3 rounded" />
                <div className="skeleton h-3 w-2/3 rounded" />
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function EmptyRoom() {
  const room = useStore((s) => s.rooms.find((r) => r.id === s.activeRoomId));
  const bot = useStore((s) => s.botById(room?.bot_module_id));
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 px-8 text-center">
      {bot ? (
        <>
          <PlanetAvatar planet={bot.avatar} color={bot.color} icon={bot.icon} size={72} />
          <div className="text-[18px] font-semibold" style={{ color: bot.color }}>
            {bot.name}
          </div>
          <p className="max-w-md text-muted">{bot.intro}</p>
        </>
      ) : (
        <>
          <div className="text-[18px] font-semibold">Chào mừng tới Sảnh Orbit</div>
          <p className="max-w-md text-muted">
            Gõ <span className="font-semibold text-brand">@</span> để gọi một bot, hoặc cứ nói bình thường — Mercury sẽ chuyển tin tới đúng bot.
          </p>
        </>
      )}
    </div>
  );
}
