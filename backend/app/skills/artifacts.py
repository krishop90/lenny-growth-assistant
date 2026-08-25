"""Artifact generation skill: produce a Markdown doc or a single self-contained
HTML/CSS snippet that the frontend renders in a sandboxed viewer."""

ARTIFACT_SYSTEM = """You generate a single rendered artifact from the conversation.

Rules:
- If the user wants a document, summary, checklist, or written piece -> Markdown.
- If the user wants a page, layout, table, chart, or visual -> ONE self-contained
  HTML document with inline <style>. No external scripts, no external network
  requests, no <script> that calls out. Keep it self-contained and safe.
- Ground any factual content in the provided CONTEXT and cite inline [n].
- Output ONLY the artifact body. No explanation, no code fences."""


def build_artifact_prompt(request: str, context_block: str, want_html: bool) -> str:
    fmt = "a single self-contained HTML document (inline CSS only)" if want_html \
        else "a Markdown document"
    return f"""{ARTIFACT_SYSTEM}

Produce {fmt} for this request:
{request}

CONTEXT (numbered transcript excerpts, cite as [n] where relevant):
{context_block}"""
