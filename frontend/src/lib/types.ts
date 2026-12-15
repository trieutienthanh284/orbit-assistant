export type Bot = {
  module_id: string;
  name: string;
  handle: string;
  role: string;
  icon: string;
  color: string;
  avatar: string;
  intro: string;
  quick_actions: string[];
  has_room: boolean;
};

export type Room = {
  id: string;
  kind: "group" | "dm";
  name: string;
  bot_module_id: string | null;
  unread: number;
};

export type SourceRef = { name: string; url?: string | null; fetched_at: string };

export type BlockAction = {
  id: string;
  label: string;
  payload: Record<string, unknown>;
  style: "primary" | "secondary" | "danger" | "link";
};

export type Block = {
  id: string;
  type: string;
  owner_module: string;
  data: Record<string, unknown>;
  actions: BlockAction[];
  meta: { sources: SourceRef[]; collapsible?: boolean; state?: string | null };
};

export type Message = {
  id: number;
  room_id: string;
  sender_kind: "user" | "bot" | "system";
  sender_module_id: string | null;
  text: string;
  blocks: Block[];
  task_id: string | null;
  client_msg_id?: string | null;
  archived: boolean;
  created_at: string;
  pending?: boolean;
};

export type Prefs = { theme: "dark" | "light"; right_panel: boolean };

export type PanelData = {
  today: { id: string; start: string; end?: string; title: string; color?: string; all_day?: boolean }[];
  upcoming: { id: string; start: string; end?: string; title: string; color?: string; all_day?: boolean }[];
  pending: { kind: "source" | "action"; id: string; label: string; module_id: string }[];
  sources: {
    id: string;
    name: string;
    module_id: string;
    status: "pending" | "approved" | "denied" | "revoked";
    health: "ok" | "degraded" | "broken" | "unknown";
    last_error_kind: string | null;
  }[];
  calendar_connected: boolean;
};
