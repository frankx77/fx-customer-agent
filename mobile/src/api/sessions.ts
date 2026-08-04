import { api } from "./http";
import type { ChatMessage, Session } from "@/types";

export function createSession(userId: string): Promise<{ session: Session }> {
  return api("/sessions", {
    method: "POST",
    body: JSON.stringify({ user_id: userId }),
  });
}

export function listSessions(userId: string): Promise<{ sessions: Session[] }> {
  return api(`/sessions?user_id=${encodeURIComponent(userId)}`);
}

export function sessionMessages(sessionId: string): Promise<{ messages: ChatMessage[] }> {
  return api(`/sessions/${encodeURIComponent(sessionId)}/messages`);
}

export function deleteSession(sessionId: string): Promise<{ deleted: boolean }> {
  return api(`/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
}
