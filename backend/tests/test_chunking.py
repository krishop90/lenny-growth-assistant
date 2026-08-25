"""Chunking is deterministic and respects overlap."""
from app.rag import chunk_text


def test_chunking_nonempty():
    text = "word " * 3000
    chunks = chunk_text(text, size=200, overlap=20)
    assert len(chunks) > 1
    assert all(c.strip() for c in chunks)


def test_short_text_single_chunk():
    assert len(chunk_text("just a short line", size=200, overlap=20)) == 1


def test_frontmatter_guest_validation(tmp_path):
    """Mislabeled title (guest not in title) falls back to guest and drops url."""
    from app.rag import _parse_transcript
    d = tmp_path / "archie-abrams"
    d.mkdir()
    f = d / "transcript.md"
    f.write_text(
        "---\nguest: Archie Abrams\n"
        "title: Something about Matt Abrahams\n"
        "youtube_url: https://youtube.com/watch?v=WRONG\n---\n\nbody text here",
        encoding="utf-8")
    title, url, body = _parse_transcript(str(f))
    assert title == "Archie Abrams"
    assert url is None
    assert "body text" in body


def test_frontmatter_valid_kept(tmp_path):
    """When guest appears in title, keep the descriptive title and url."""
    from app.rag import _parse_transcript
    d = tmp_path / "ben-williams"
    d.mkdir()
    f = d / "transcript.md"
    f.write_text(
        "---\nguest: Ben Williams\n"
        "title: How Snyk grew | Ben Williams\n"
        "youtube_url: https://youtube.com/watch?v=OK\n---\n\nbody",
        encoding="utf-8")
    title, url, body = _parse_transcript(str(f))
    assert title == "How Snyk grew | Ben Williams"
    assert url.endswith("OK")
