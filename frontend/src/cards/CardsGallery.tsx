import { useStore } from "../lib/store";
import { BlockView } from "./registry";
import { SAMPLE_BLOCKS } from "./samples";
import { CardEnv } from "./shell";

/** Trang dev /#/cards: mẫu mọi type card (spec 4.5). Nút không gửi lên server. */
export function CardsGallery() {
  const bot = useStore((s) => s.botById);
  const theme = useStore((s) => s.prefs.theme);
  const setTheme = useStore((s) => s.setTheme);
  return (
    <CardEnv.Provider value={{ preview: true }}>
      <div className="h-full overflow-y-auto bg-bg" data-testid="cards-gallery">
        <div className="mx-auto max-w-[760px] px-5 py-6">
          <div className="mb-5 flex items-center gap-3">
            <h1 className="text-lg font-semibold">Mẫu card</h1>
            <span className="text-[13px] text-faint">{SAMPLE_BLOCKS.length} mẫu · dữ liệu giả</span>
            <button type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              className="ml-auto rounded-lg border border-line px-2.5 py-1 text-[13px] hover:border-brand">
              {theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}
            </button>
            <a href="#/" className="rounded-lg border border-line px-2.5 py-1 text-[13px] hover:border-brand">← Về Orbit</a>
          </div>
          <div className="space-y-5">
            {SAMPLE_BLOCKS.map((block) => (
              <section key={block.id} data-sample={block.type}>
                <div className="mb-1 font-mono text-[11.5px] text-faint">
                  {block.type} · {block.owner_module}
                  {block.meta.state ? ` · state=${block.meta.state}` : ""}
                </div>
                <BlockView block={block} messageId={0} accent={bot(block.owner_module)?.color ?? "#8B5CF6"} />
              </section>
            ))}
          </div>
        </div>
      </div>
    </CardEnv.Provider>
  );
}
