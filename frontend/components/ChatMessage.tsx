"use client";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ExternalLink, Sparkles, FileText, Code2 } from "lucide-react";
import type { ChatMessage as Msg } from "@/lib/api";

export default function ChatMessage({
  msg,
  dark,
  onOpenArtifact,
}: {
  msg: Msg;
  dark: boolean;
  onOpenArtifact?: () => void;
}) {
  const isUser = msg.role === "user";

  if (isUser) {
    return (
      <div className="rise flex justify-end">
        <div className="max-w-[80%] rounded-2xl rounded-br-md bg-userbubble px-4 py-2.5 text-[15px] text-ink">
          <p className="whitespace-pre-wrap">{msg.content}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="rise flex gap-3">
      <div className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-accent/15 text-accent">
        <Sparkles size={14} />
      </div>
      <div className="min-w-0 flex-1">
        <div className={`prose prose-sm max-w-none ${dark ? "prose-invert" : ""} prose-p:my-2 prose-headings:mt-4 prose-headings:mb-2 prose-pre:bg-surface2 prose-table:text-sm`}>
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
        </div>

        {msg.artifact && onOpenArtifact && (
          <button
            onClick={onOpenArtifact}
            className="mt-3 inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:border-accent"
          >
            {msg.artifact.type === "html" ? <Code2 size={13} /> : <FileText size={13} />}
            View artifact
            <span className="text-dim">· {msg.artifact.title}</span>
          </button>
        )}

        {msg.citations && msg.citations.length > 0 && (
          <div className="mt-3">
            <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-dim">
              Sources
            </p>
            <div className="flex flex-wrap gap-1.5">
              {msg.citations.map((c) =>
                c.url ? (
                  <a
                    key={c.ref}
                    href={c.url}
                    target="_blank"
                    rel="noreferrer"
                    title={c.episode_title}
                    className="inline-flex max-w-[260px] items-center gap-1 rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-link transition-colors hover:border-accent"
                  >
                    <span className="text-dim">[{c.ref}]</span>
                    <span className="truncate">{c.episode_title}</span>
                    <ExternalLink size={11} className="shrink-0" />
                  </a>
                ) : (
                  <span
                    key={c.ref}
                    title={c.episode_title}
                    className="inline-flex max-w-[260px] items-center gap-1 rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-dim"
                  >
                    <span>[{c.ref}]</span>
                    <span className="truncate">{c.episode_title}</span>
                  </span>
                )
              )}
            </div>
          </div>
        )}

        {msg.latency_ms != null && (
          <p className="mt-2 font-mono text-[10px] text-dim">
            {msg.provider} · {(msg.latency_ms / 1000).toFixed(1)}s
          </p>
        )}
      </div>
    </div>
  );
}
