"use client";
import { useEffect, useRef, useState, useCallback } from "react";
import { Send, Loader2, PenLine, PanelLeft, Circle, Trash2 } from "lucide-react";
import {
  createSession, getHealth, listSessions, getSession, sendMessage, deleteSession,
  type ChatMessage as Msg, type Artifact, type Health, type SessionMeta,
} from "@/lib/api";
import ChatMessage from "@/components/ChatMessage";
import ArtifactViewer from "@/components/ArtifactViewer";
import ThemeToggle from "@/components/ThemeToggle";

const SUGGESTIONS = [
  "How should early-stage startups think about growth?",
  "How do you build a high-performing growth team?",
  "Write a Ship 30 essay on when to invest in new acquisition channels",
  "Build an HTML one-pager with a styled table of growth tactics",
];

export default function Home() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [health, setHealth] = useState<Health | null>(null);
  const [provider, setProvider] = useState("ollama");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionMeta[]>([]);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [artifact, setArtifact] = useState<Artifact | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);

  // theme: sync from what the anti-flash script set, then persist on change
  useEffect(() => {
    const t = (document.documentElement.getAttribute("data-theme") as "dark" | "light") || "dark";
    setTheme(t);
  }, []);
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("theme", theme); } catch {}
  }, [theme]);

  const refreshSessions = useCallback(async () => {
    try { setSessions(await listSessions()); } catch {}
  }, []);

  useEffect(() => {
    (async () => {
      try { const h = await getHealth(); setHealth(h); setProvider(h.provider); }
      catch { setError("Can't reach the backend. Is it running on " + (process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000") + "?"); }
      refreshSessions();
    })();
  }, [refreshSessions]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  function autoGrow() {
    const el = taRef.current; if (!el) return;
    el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 180) + "px";
  }

  function newChat() {
    // Lazy: a real session is created when the first message is sent.
    setSessionId(null); setMessages([]); setArtifact(null); setError(null);
  }

  async function deleteChat(id: string, e: React.MouseEvent) {
    e.stopPropagation();
    try {
      await deleteSession(id);
      if (id === sessionId) newChat();
      setSessions((prev) => prev.filter((s) => s.id !== id));
    } catch { setError("Could not delete that chat."); }
  }

  async function openSession(id: string) {
    try {
      const s = await getSession(id);
      setSessionId(s.id); setMessages(s.messages || []); setArtifact(null); setError(null);
      const withArt = [...(s.messages || [])].reverse().find((m) => m.artifact);
      if (withArt?.artifact) setArtifact(withArt.artifact);
    } catch { setError("Could not open that chat."); }
  }

  async function submit(text: string) {
    if (!text.trim() || loading) return;
    setError(null); setInput("");
    if (taRef.current) taRef.current.style.height = "auto";
    setMessages((m) => [...m, { role: "user", content: text }]);
    setLoading(true);
    try {
      let sid = sessionId;
      if (!sid) { const s = await createSession(); sid = s.id; setSessionId(sid); }
      const res = await sendMessage(sid, text, provider);
      const m: Msg = { ...res.message, provider: res.provider, latency_ms: res.latency_ms };
      setMessages((prev) => [...prev, m]);
      if (m.artifact) setArtifact(m.artifact);
      refreshSessions();
    } catch (e: any) {
      setError(e.message || "Something went wrong");
      setMessages((prev) => [...prev, { role: "assistant", content: "⚠️ " + (e.message || "Request failed") }]);
    } finally { setLoading(false); }
  }

  const dbOk = health?.database === "ok";
  const llmOk = health?.llm_reachable;

  return (
    <div className="flex h-screen overflow-hidden bg-bg text-ink">
      {/* ============ Sidebar ============ */}
      <aside
        className={`${sidebarOpen ? "w-64" : "w-0"} hidden shrink-0 flex-col overflow-hidden border-r border-line bg-surface transition-[width] duration-200 md:flex`}
      >
        <div className="p-3">
          <button
            onClick={newChat}
            className="flex w-full items-center gap-2 rounded-lg border border-line bg-elevated px-3 py-2 text-sm font-medium text-ink shadow-panel transition-colors hover:border-accent"
          >
            <PenLine size={15} /> New chat
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-auto px-2 pb-2">
          <p className="px-2 pb-1 pt-2 text-[11px] font-medium uppercase tracking-wide text-dim">
            History
          </p>
          {sessions.length === 0 && (
            <p className="px-2 text-xs text-dim">No conversations yet.</p>
          )}
          {sessions.map((s) => (
            <div
              key={s.id}
              className={`group mb-0.5 flex items-center gap-1 rounded-lg pr-1 transition-colors hover:bg-surface2 ${
                s.id === sessionId ? "bg-surface2" : ""
              }`}
            >
              <button
                onClick={() => openSession(s.id)}
                className={`min-w-0 flex-1 truncate px-2.5 py-2 text-left text-[13px] ${
                  s.id === sessionId ? "text-ink" : "text-dim"
                }`}
                title={s.title}
              >
                {s.title || "Untitled"}
              </button>
              <button
                onClick={(e) => deleteChat(s.id, e)}
                className="grid h-7 w-7 shrink-0 place-items-center rounded-md text-dim opacity-0 transition-opacity hover:text-danger group-hover:opacity-100"
                aria-label="Delete chat"
                title="Delete chat"
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      </aside>

      {/* ============ Main column ============ */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* header */}
        <header className="flex items-center justify-between border-b border-line px-4 py-3">
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setSidebarOpen((v) => !v)}
              className="hidden h-8 w-8 place-items-center rounded-lg text-dim hover:bg-surface2 hover:text-ink md:grid"
              aria-label="Toggle sidebar"
            >
              <PanelLeft size={16} />
            </button>
            <div className="flex items-baseline gap-2">
              <span className="wordmark text-lg text-ink">Lenny</span>
              <span className="text-sm font-medium text-dim">Growth Assistant</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-3 text-[11px] text-dim sm:flex">
              <span className="inline-flex items-center gap-1.5" title={`database: ${health?.database ?? "…"}`}>
                <Circle size={7} className={dbOk ? "fill-accent text-accent" : "fill-danger text-danger"} /> db
              </span>
              <span className="inline-flex items-center gap-1.5" title={`model reachable: ${llmOk}`}>
                <Circle size={7} className={llmOk ? "fill-accent text-accent" : "fill-dim text-dim"} /> model
              </span>
            </div>
            <label className="flex items-center gap-1.5 text-xs text-dim">
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
                className="rounded-lg border border-line bg-surface px-2 py-1.5 text-ink outline-none"
              >
                <option value="ollama">Ollama · local</option>
                <option value="groq">Groq · cloud</option>
              </select>
            </label>
            <ThemeToggle theme={theme} onToggle={() => setTheme(theme === "dark" ? "light" : "dark")} />
          </div>
        </header>

        {/* body: chat + artifact */}
        <div className="flex min-h-0 flex-1">
          <section className={`flex min-w-0 flex-col ${artifact ? "hidden lg:flex lg:w-1/2" : "flex-1"}`}>
            <div ref={scrollRef} className="min-h-0 flex-1 overflow-auto">
              <div className="mx-auto max-w-3xl px-4 py-6">
                {messages.length === 0 ? (
                  <div className="mt-[12vh] text-center">
                    <h2 className="wordmark text-3xl text-ink">Ask anything about growth.</h2>
                    <p className="mx-auto mt-3 max-w-md text-sm text-dim">
                      Every answer is grounded in Lenny&apos;s Podcast transcripts, with sources you can open.
                    </p>
                    <div className="mx-auto mt-6 grid max-w-lg gap-2 sm:grid-cols-2">
                      {SUGGESTIONS.map((s) => (
                        <button
                          key={s}
                          onClick={() => submit(s)}
                          className="rounded-xl border border-line bg-surface px-4 py-3 text-left text-[13px] text-dim transition-colors hover:border-accent hover:text-ink"
                        >
                          {s}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="space-y-6">
                    {messages.map((m, i) => (
                      <ChatMessage
                        key={i}
                        msg={m}
                        dark={theme === "dark"}
                        onOpenArtifact={m.artifact ? () => setArtifact(m.artifact!) : undefined}
                      />
                    ))}
                    {loading && (
                      <div className="flex items-center gap-2 text-sm text-dim">
                        <Loader2 size={14} className="animate-spin" /> thinking…
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {error && (
              <div className="mx-4 mb-2 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
                {error}
              </div>
            )}

            {/* composer */}
            <div className="border-t border-line px-4 py-3">
              <div className="mx-auto flex max-w-3xl items-end gap-2">
                <textarea
                  ref={taRef}
                  value={input}
                  onChange={(e) => { setInput(e.target.value); autoGrow(); }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(input); }
                  }}
                  rows={1}
                  placeholder="Ask a growth question…  (Shift+Enter for a new line)"
                  className="max-h-[180px] flex-1 resize-none rounded-xl border border-line bg-surface px-4 py-3 text-[15px] text-ink outline-none placeholder:text-dim focus:border-accent"
                />
                <button
                  onClick={() => submit(input)}
                  disabled={loading || !input.trim()}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-accent text-accent-ink transition-colors hover:bg-accent-hover disabled:opacity-40"
                  aria-label="Send"
                >
                  {loading ? <Loader2 size={17} className="animate-spin" /> : <Send size={17} />}
                </button>
              </div>
            </div>
          </section>

          {artifact && (
            <section className="w-full border-l border-line lg:w-1/2">
              <ArtifactViewer artifact={artifact} dark={theme === "dark"} onClose={() => setArtifact(null)} />
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
