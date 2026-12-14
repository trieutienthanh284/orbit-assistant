import { create } from "zustand";
import { api } from "./api";
import type { Bot, Message, PanelData, Prefs, Room } from "./types";

type RoomMessages = { items: Message[]; hasMore: boolean; loading: boolean; loaded: boolean };

type State = {
  bots: Bot[];
  rooms: Room[];
  activeRoomId: string;
  messages: Record<string, RoomMessages>;
  typing: Record<string, string[]>; // room → module ids đang xử lý
  prefs: Prefs;
  panelOpen: boolean; // panel dạng cột (cửa sổ rộng) — lưu trong prefs
  panelOverlay: boolean; // panel dạng ngăn trượt (cửa sổ hẹp) — không lưu
  panel: PanelData | null;
  connected: boolean;
  draftInsert: { roomId: string; text: string; nonce: number } | null;
  ready: boolean;

  init: () => Promise<void>;
  selectRoom: (roomId: string) => Promise<void>;
  loadOlder: (roomId: string) => Promise<number>;
  receive: (m: Message) => void;
  addOptimistic: (m: Message) => void;
  setTyping: (roomId: string, bot: string, on: boolean) => void;
  setTheme: (t: Prefs["theme"]) => void;
  togglePanel: (inline: boolean) => void;
  closeOverlay: () => void;
  setConnected: (c: boolean) => void;
  insertDraft: (text: string) => void;
  taskClosed: (roomId: string, taskId: string, messageIds: number[]) => void;
  refreshPanel: () => void;
  botById: (id: string | null | undefined) => Bot | undefined;
};

const PAGE = 50;
const emptyRoom = (): RoomMessages => ({ items: [], hasMore: true, loading: false, loaded: false });

export function applyTheme(theme: Prefs["theme"]) {
  document.documentElement.dataset.theme = theme;
}

export const useStore = create<State>((set, get) => ({
  bots: [],
  rooms: [],
  activeRoomId: "lobby",
  messages: {},
  typing: {},
  prefs: { theme: "dark", right_panel: true },
  panelOpen: true,
  panelOverlay: false,
  panel: null,
  connected: false,
  draftInsert: null,
  ready: false,

  async init() {
    const [bots, rooms, prefs, panel] = await Promise.all([api.bots(), api.rooms(), api.prefs(), api.panel()]);
    applyTheme(prefs.theme);
    set({ bots, rooms, prefs, panel, panelOpen: prefs.right_panel, ready: true });
    await get().selectRoom(get().activeRoomId);
  },

  async selectRoom(roomId) {
    set((s) => ({
      activeRoomId: roomId,
      rooms: s.rooms.map((r) => (r.id === roomId ? { ...r, unread: 0 } : r)),
    }));
    const cur = get().messages[roomId];
    if (!cur?.loaded) {
      set((s) => ({ messages: { ...s.messages, [roomId]: { ...emptyRoom(), loading: true } } }));
      const page = await api.messages(roomId, undefined, PAGE);
      set((s) => ({
        messages: {
          ...s.messages,
          [roomId]: { items: page.messages, hasMore: page.has_more, loading: false, loaded: true },
        },
      }));
    }
    void api.markRead(roomId);
  },

  async loadOlder(roomId) {
    const cur = get().messages[roomId];
    if (!cur || cur.loading || !cur.hasMore || cur.items.length === 0) return 0;
    set((s) => ({ messages: { ...s.messages, [roomId]: { ...cur, loading: true } } }));
    const oldest = cur.items.find((m) => m.id > 0)?.id;
    const page = await api.messages(roomId, oldest, PAGE);
    const now = get().messages[roomId] ?? cur;
    set((s) => ({
      messages: {
        ...s.messages,
        [roomId]: { ...now, items: [...page.messages, ...now.items], hasMore: page.has_more, loading: false },
      },
    }));
    return page.messages.length;
  },

  receive(m) {
    set((s) => {
      const room = s.messages[m.room_id];
      let rooms = s.rooms;
      if (m.room_id !== s.activeRoomId && m.sender_kind !== "user") {
        rooms = rooms.map((r) => (r.id === m.room_id ? { ...r, unread: r.unread + 1 } : r));
      }
      if (!room?.loaded) return { rooms };
      const items = room.items.filter(
        (x) => x.id !== m.id && !(m.client_msg_id && x.client_msg_id === m.client_msg_id),
      );
      items.push(m);
      return { rooms, messages: { ...s.messages, [m.room_id]: { ...room, items } } };
    });
    if (m.room_id === get().activeRoomId && m.sender_kind !== "user") void api.markRead(m.room_id);
  },

  addOptimistic(m) {
    set((s) => {
      const room = s.messages[m.room_id] ?? { ...emptyRoom(), loaded: true, hasMore: false };
      return { messages: { ...s.messages, [m.room_id]: { ...room, items: [...room.items, m] } } };
    });
  },

  setTyping(roomId, bot, on) {
    set((s) => {
      const cur = s.typing[roomId] ?? [];
      const next = on ? [...new Set([...cur, bot])] : cur.filter((b) => b !== bot);
      return { typing: { ...s.typing, [roomId]: next } };
    });
  },

  setTheme(theme) {
    applyTheme(theme);
    set((s) => ({ prefs: { ...s.prefs, theme } }));
    void api.setPrefs({ theme });
  },

  togglePanel(inline) {
    if (!inline) {
      set((s) => ({ panelOverlay: !s.panelOverlay }));
      return;
    }
    const open = !get().panelOpen;
    set((s) => ({ panelOpen: open, panelOverlay: false, prefs: { ...s.prefs, right_panel: open } }));
    void api.setPrefs({ right_panel: open });
  },

  closeOverlay() {
    set({ panelOverlay: false });
  },

  setConnected(connected) {
    set({ connected });
  },

  insertDraft(text) {
    set({ draftInsert: { roomId: get().activeRoomId, text, nonce: Date.now() } });
  },

  taskClosed(roomId, taskId, messageIds) {
    // tin của task đã đóng → archived; chip task_summary đến ngay sau qua message_created
    set((s) => {
      const room = s.messages[roomId];
      if (!room?.loaded) return {};
      const ids = new Set(messageIds);
      const items = room.items.filter((m) => m.task_id !== taskId && !ids.has(m.id));
      return { messages: { ...s.messages, [roomId]: { ...room, items } } };
    });
  },

  refreshPanel() {
    void api.panel().then((panel) => set({ panel }));
  },

  botById(id) {
    return id ? get().bots.find((b) => b.module_id === id) : undefined;
  },
}));
