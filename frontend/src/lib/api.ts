import type { Bot, Message, PanelData, Prefs, Room } from "./types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) throw new Error(`${init?.method ?? "GET"} ${path} → ${res.status}`);
  return (await res.json()) as T;
}

export const api = {
  bots: () => req<Bot[]>("/api/bots"),
  rooms: () => req<Room[]>("/api/rooms"),
  messages: (roomId: string, before?: number, limit = 50) => {
    const q = new URLSearchParams({ limit: String(limit) });
    if (before !== undefined) q.set("before", String(before));
    return req<{ messages: Message[]; has_more: boolean }>(
      `/api/rooms/${encodeURIComponent(roomId)}/messages?${q}`,
    );
  },
  markRead: (roomId: string) =>
    req<{ ok: boolean }>(`/api/rooms/${encodeURIComponent(roomId)}/read`, { method: "POST" }),
  prefs: () => req<Prefs>("/api/prefs"),
  setPrefs: (p: Partial<Prefs>) => req<Prefs>("/api/prefs", { method: "PUT", body: JSON.stringify(p) }),
  panel: () => req<PanelData>("/api/panel/today"),
  taskMessages: (taskId: string) =>
    req<{ task: { id: string; title: string; summary: string; status: string }; messages: Message[] }>(
      `/api/tasks/${encodeURIComponent(taskId)}/messages`,
    ),
};
