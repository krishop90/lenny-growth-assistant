const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export interface Citation {
  ref: number;
  episode_title: string;
  source: string;
  url?: string | null;
  snippet: string;
}
export interface Artifact {
  type: "markdown" | "html";
  title: string;
  content: string;
}
export interface ChatMessage {
  id?: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[] | null;
  artifact?: Artifact | null;
  latency_ms?: number;
  provider?: string;
}
export interface SessionMeta {
  id: string;
  title: string;
  provider: string;
  created_at: string;
  updated_at: string;
}
export interface Health {
  status: string;
  database: string;
  provider: string;
  model: string;
  llm_reachable: boolean;
}

async function jsonOrThrow(r: Response) {
  if (!r.ok) {
    const e = await r.json().catch(() => ({ detail: r.statusText }));
    const msg = typeof e.detail === "string" ? e.detail : JSON.stringify(e.detail);
    throw new Error(msg);
  }
  return r.json();
}

export const getHealth = (): Promise<Health> =>
  jsonOrThrow_get(`${API}/api/health`);
async function jsonOrThrow_get(url: string) {
  return jsonOrThrow(await fetch(url));
}

export async function listSessions(): Promise<SessionMeta[]> {
  return jsonOrThrow(await fetch(`${API}/api/sessions`));
}

export async function getSession(
  id: string
): Promise<SessionMeta & { messages: ChatMessage[] }> {
  return jsonOrThrow(await fetch(`${API}/api/sessions/${id}`));
}

export async function createSession(): Promise<{ id: string }> {
  return jsonOrThrow(
    await fetch(`${API}/api/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    })
  );
}

export async function sendMessage(sessionId: string, message: string, provider?: string) {
  return jsonOrThrow(
    await fetch(`${API}/api/sessions/${sessionId}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, provider }),
    })
  );
}

export async function deleteSession(id: string): Promise<void> {
  const r = await fetch(`${API}/api/sessions/${id}`, { method: "DELETE" });
  if (!r.ok && r.status !== 204) {
    const e = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(typeof e.detail === "string" ? e.detail : JSON.stringify(e.detail));
  }
}
