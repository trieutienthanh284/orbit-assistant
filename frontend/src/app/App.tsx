import { useEffect, useState } from "react";
import { ChatHeader } from "../components/ChatHeader";
import { Composer } from "../components/Composer";
import { MessageList } from "../components/MessageList";
import { RightPanel } from "../components/RightPanel";
import { Sidebar } from "../components/Sidebar";
import { useStore } from "../lib/store";
import { connectWs } from "../lib/ws";

const PANEL_MIN_WIDTH = 1280;

function useWindowWidth() {
  const [w, setW] = useState(() => window.innerWidth);
  useEffect(() => {
    const on = () => setW(window.innerWidth);
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  return w;
}

export function App() {
  const ready = useStore((s) => s.ready);
  const panelOpen = useStore((s) => s.panelOpen);
  const init = useStore((s) => s.init);
  const [error, setError] = useState<string | null>(null);
  const width = useWindowWidth();

  useEffect(() => {
    init().catch((e: unknown) => setError(String(e)));
    connectWs();
  }, [init]);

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

  return (
    <div className="flex h-full" data-ready={ready ? "1" : "0"}>
      <Sidebar />
      <main className="flex min-w-0 flex-1 flex-col bg-bg">
        <ChatHeader />
        <div className="mx-auto flex min-h-0 w-full max-w-[900px] flex-1 flex-col">
          <MessageList />
          <Composer />
        </div>
      </main>
      {panelOpen && width >= PANEL_MIN_WIDTH && <RightPanel />}
    </div>
  );
}
