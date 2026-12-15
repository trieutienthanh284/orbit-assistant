import { useStore } from "./store";
import type { Message } from "./types";

type ServerEvent =
  | { type: "message_created" | "message_updated"; data: Message }
  | { type: "bot_typing"; data: { room_id: string; bot: string; typing: boolean } }
  | { type: "routing_notice"; data: { room_id: string; to_bot: string } }
  | { type: "task_closed"; data: { task_id: string; room_id: string; summary: string; message_ids: number[] } }
  | { type: "pong" | "toast"; data: Record<string, unknown> };

let socket: WebSocket | null = null;
let retry = 0;
const queue: string[] = [];

export function connectWs() {
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  socket = ws;
  ws.onopen = () => {
    retry = 0;
    useStore.getState().setConnected(true);
    while (queue.length) ws.send(queue.shift()!);
  };
  ws.onclose = () => {
    useStore.getState().setConnected(false);
    const delay = Math.min(5000, 300 * 2 ** retry++);
    setTimeout(connectWs, delay);
  };
  ws.onmessage = (ev) => {
    const e = JSON.parse(ev.data) as ServerEvent;
    const st = useStore.getState();
    switch (e.type) {
      case "message_created":
      case "message_updated":
        st.receive(e.data);
        // card hệ thống (duyệt nguồn, nguồn lỗi…) đổi dữ liệu panel phải
        if (e.type === "message_updated" || e.data.sender_module_id === "system" || e.data.sender_module_id === "schedule") st.refreshPanel();
        break;
      case "task_closed":
        st.taskClosed(e.data.room_id, e.data.task_id, e.data.message_ids ?? []);
        break;
      case "bot_typing":
        st.setTyping(e.data.room_id, e.data.bot, e.data.typing);
        break;
      default:
        break;
    }
  };
}

function send(type: string, data: Record<string, unknown>) {
  const payload = JSON.stringify({ type, data });
  if (socket && socket.readyState === WebSocket.OPEN) socket.send(payload);
  else queue.push(payload);
}

export function sendAction(messageId: number, blockId: string, actionId: string, payload: Record<string, unknown>) {
  send("card_action", { message_id: messageId, block_id: blockId, action_id: actionId, payload });
}

let tempId = -1;

export function sendMessage(roomId: string, text: string) {
  const client_msg_id = `c_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
  useStore.getState().addOptimistic({
    id: tempId--,
    room_id: roomId,
    sender_kind: "user",
    sender_module_id: null,
    text,
    blocks: [],
    task_id: null,
    client_msg_id,
    archived: false,
    created_at: new Date().toISOString(),
    pending: true,
  });
  send("send_message", { room_id: roomId, text, client_msg_id });
}
