import { useEffect, useState } from "react";
import { CardsGallery } from "../cards/CardsGallery";
import { ChatHeader } from "../components/ChatHeader";
import { Composer } from "../components/Composer";
import { MessageList } from "../components/MessageList";
import { RightPanel } from "../components/RightPanel";
import { Sidebar } from "../components/Sidebar";
import { useStore } from "../lib/store";
import { connectWs } from "../lib/ws";
import { useHash, useLayout } from "./layout";

export function App() {
  const ready = useStore((s) => s.ready);
  const panelOpen = useStore((s) => s.panelOpen);
  const panelOverlay = useStore((s) => s.panelOverlay);
  const closeOverlay = useStore((s) => s.closeOverlay);
  const activeRoomId = useStore((s) => s.activeRoomId);
  const init = useStore((s) => s.init);
  const [error, setError] = useState<string | null>(null);
  const { rail, panelInline } = useLayout();
  const hash = useHash();

  useEffect(() => {
    init().catch((e: unknown) => setError(String(e)));
    connectWs();
  }, [init]);

  // Ngăn trượt: đóng khi nhấn Esc, khi đổi phòng, hoặc khi cửa sổ đủ rộng để panel thành cột.
  useEffect(() => {
    if (!panelOverlay) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && closeOverlay();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [panelOverlay, closeOverlay]);
  useEffect(() => closeOverlay(), [activeRoomId, panelInline, closeOverlay]);

  if (error) {
    return (
      <div className="grid h-full place-items-center p-8 text-center text-muted">
        <div>
          <div className="mb-2 text-lg font-semibold text-fg">Không kết nối được backend Orbit</div>
          <code className="text-[12px]">{error}</code>
        </div>
      </div>
    );
  }

  if (hash === "#/cards") return ready ? <CardsGallery /> : null;

  return (
    <div className="relative flex h-full overflow-hidden" data-ready={ready ? "1" : "0"}>
      <Sidebar rail={rail} />
      <main className="flex min-w-0 flex-1 flex-col bg-bg">
        <ChatHeader panelInline={panelInline} />
        <div className="mx-auto flex min-h-0 w-full max-w-[892px] flex-1 flex-col">
          <MessageList />
          <Composer />
        </div>
      </main>
      {panelInline && panelOpen && <RightPanel />}
      {!panelInline && panelOverlay && (
        <>
          <div className="absolute inset-0 z-20 bg-black/30" onClick={closeOverlay} data-testid="panel-backdrop" />
          <div className="animate-slide-in absolute top-0 right-0 bottom-0 z-30 shadow-[var(--shadow)]">
            <RightPanel overlay />
          </div>
        </>
      )}
    </div>
  );
}
