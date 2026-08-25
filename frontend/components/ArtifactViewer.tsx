"use client";
import { useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import DOMPurify from "isomorphic-dompurify";
import { X, FileText, Code2, Copy, Check, ShieldCheck } from "lucide-react";
import type { Artifact } from "@/lib/api";

export default function ArtifactViewer({
  artifact,
  dark,
  onClose,
}: {
  artifact: Artifact;
  dark: boolean;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const cleanHtml = useMemo(
    () =>
      artifact.type === "html"
        ? DOMPurify.sanitize(artifact.content, { USE_PROFILES: { html: true } })
        : "",
    [artifact]
  );

  function copy() {
    navigator.clipboard.writeText(artifact.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="flex h-full flex-col bg-surface">
      <header className="flex items-center justify-between border-b border-line px-4 py-3">
        <div className="flex min-w-0 items-center gap-2 text-sm font-medium text-ink">
          {artifact.type === "html" ? <Code2 size={15} /> : <FileText size={15} />}
          <span className="truncate">{artifact.title}</span>
          <span className="rounded bg-surface2 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-dim">
            {artifact.type}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={copy}
            className="grid h-8 w-8 place-items-center rounded-lg text-dim hover:bg-surface2 hover:text-ink"
            aria-label="Copy source"
          >
            {copied ? <Check size={15} className="text-accent" /> : <Copy size={15} />}
          </button>
          <button
            onClick={onClose}
            className="grid h-8 w-8 place-items-center rounded-lg text-dim hover:bg-surface2 hover:text-ink"
            aria-label="Close artifact"
          >
            <X size={15} />
          </button>
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-auto">
        {artifact.type === "html" ? (
          <iframe
            title={artifact.title}
            sandbox=""
            srcDoc={cleanHtml}
            className="h-full w-full bg-white"
          />
        ) : (
          <div className={`prose prose-sm max-w-none p-6 ${dark ? "prose-invert" : ""}`}>
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{artifact.content}</ReactMarkdown>
          </div>
        )}
      </div>

      {artifact.type === "html" && (
        <footer className="flex items-center gap-1.5 border-t border-line px-4 py-2 text-[11px] text-dim">
          <ShieldCheck size={12} className="text-accent" />
          Sanitized (DOMPurify) and rendered in a fully sandboxed iframe — no scripts, no network.
        </footer>
      )}
    </div>
  );
}
