"""Retrieval-Augmented Generation: chunking, embedding, ingestion, retrieval.

Design note: embeddings run on CPU (fastembed) so the GPU stays free for the
local chat model. Retrieval is a plain function call (not an LLM tool) so weak
local models can't break grounding by fumbling a tool call."""
import logging
import os
import re
from dataclasses import dataclass

from .config import get_settings
from .database import DocumentChunk, SessionLocal

log = logging.getLogger("rag")
settings = get_settings()

_embedder = None
_enc = None
_enc_tried = False


def _get_enc():
    """Lazily load tiktoken. If it can't be fetched, fall back to word-based
    chunking so ingestion still works offline / on network failure."""
    global _enc, _enc_tried
    if _enc_tried:
        return _enc
    _enc_tried = True
    try:
        import tiktoken
        _enc = tiktoken.get_encoding("cl100k_base")
    except Exception as e:  # noqa
        log.warning(f"tiktoken unavailable, using word tokenizer fallback: {e}")
        _enc = None
    return _enc


def get_embedder():
    global _embedder
    if _embedder is None:
        from fastembed import TextEmbedding  # lazy: heavy import
        log.info("loading embedding model", extra={"event": "embed_load"})
        _embedder = TextEmbedding(model_name=settings.embedding_model)
    return _embedder


def embed(texts: list[str]) -> list[list[float]]:
    return [list(map(float, v)) for v in get_embedder().embed(texts)]


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    size = size or settings.chunk_tokens
    overlap = overlap or settings.chunk_overlap
    enc = _get_enc()
    if enc is not None:
        units = enc.encode(text)
        decode = enc.decode
    else:  # fallback: treat words as approximate tokens
        units = text.split()
        decode = lambda w: " ".join(w)  # noqa: E731
    chunks, start = [], 0
    step = max(1, size - overlap)
    while start < len(units):
        window = units[start:start + size]
        piece = decode(window).strip()
        if piece:
            chunks.append(piece)
        start += step
    return chunks


@dataclass
class Retrieved:
    ref: int
    episode_title: str
    source: str
    url: str | None
    content: str
    distance: float


def retrieve(query: str, k: int | None = None) -> list[Retrieved]:
    k = k or settings.rag_top_k
    qvec = embed([query])[0]
    with SessionLocal() as db:
        rows = db.query(
            DocumentChunk,
            DocumentChunk.embedding.cosine_distance(qvec).label("distance"),
        ).order_by("distance").limit(k).all()
    out = []
    for i, (row, distance) in enumerate(rows, start=1):
        out.append(Retrieved(
            ref=i, episode_title=row.episode_title, source=row.source,
            url=row.url, content=row.content, distance=float(distance)))
    log.info("retrieval done", extra={"event": "retrieve", "n_chunks": len(out)})
    return out


# ---------------- ingestion ----------------

def _fallback_title(path: str) -> str:
    # e.g. .../episodes/ada-chen-rekhi/transcript.md -> "Ada Chen Rekhi"
    folder = os.path.basename(os.path.dirname(path)) or os.path.basename(path)
    return re.sub(r"[-_]+", " ", folder).strip().title()


def _parse_transcript(path: str) -> tuple[str, str | None, str]:
    """Return (title, url, body). Parses YAML frontmatter when present so
    citations carry the real episode title and YouTube link."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
    except Exception as e:  # noqa
        log.warning(f"skip {path}: {e}")
        return "", None, ""

    title, url, body = _fallback_title(path), None, raw
    if raw.lstrip().startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            body = parts[2].lstrip("\n")
            try:
                import yaml
                meta = yaml.safe_load(parts[1]) or {}
                guest = (meta.get("guest") or "").strip()
                ft_title = (meta.get("title") or "").strip().replace("\n", " ")
                ft_title = re.sub(r"\s+", " ", ft_title)
                ft_url = meta.get("youtube_url") or meta.get("url")
                # The dataset has some mis-scraped episodes where title/url point
                # at a different guest. Trust the frontmatter only when the guest
                # name actually appears in the title; otherwise fall back to guest.
                if ft_title and guest and guest.lower() in ft_title.lower():
                    title, url = ft_title, ft_url
                elif guest:
                    title, url = guest, None
                elif ft_title:
                    title, url = ft_title, ft_url
            except Exception as e:  # noqa
                log.warning(f"frontmatter parse failed for {path}: {e}")
    return title, url, body


def ingest_directory(root: str, limit: int | None = None, reset: bool = False) -> dict:
    """Walk a directory of transcript files (.md/.txt/.vtt), chunk, embed, store."""
    from .database import init_db
    init_db()

    exts = (".md", ".txt", ".vtt")
    files = []
    for dirpath, _, filenames in os.walk(root):
        for fn in sorted(filenames):
            if fn.lower().endswith(exts):
                files.append(os.path.join(dirpath, fn))
    if limit:
        files = files[:limit]

    with SessionLocal() as db:
        if reset:
            db.query(DocumentChunk).delete()
            db.commit()

        total_chunks = 0
        for path in files:
            title, url, body = _parse_transcript(path)
            if not body.strip():
                continue
            # source = episode folder name (stable id), e.g. "ada-chen-rekhi"
            source = os.path.basename(os.path.dirname(path)) or os.path.relpath(path, root)
            pieces = chunk_text(body)
            if not pieces:
                continue
            vectors = embed(pieces)
            for idx, (piece, vec) in enumerate(zip(pieces, vectors)):
                db.add(DocumentChunk(
                    source=source, episode_title=title, url=url,
                    chunk_index=idx, content=piece, embedding=vec))
            db.commit()
            total_chunks += len(pieces)
            log.info(f"ingested {source} ({len(pieces)} chunks)",
                     extra={"event": "ingest_file"})

    return {"files": len(files), "chunks": total_chunks}
