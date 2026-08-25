"""CLI: ingest Lenny transcripts into pgvector.

Usage:
  python -m scripts.ingest --path /data/transcripts --limit 40 --reset
"""
import argparse
import json

from app.rag import ingest_directory


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--path", required=True, help="Directory of transcript files")
    p.add_argument("--limit", type=int, default=None, help="Max files (for quick demos)")
    p.add_argument("--reset", action="store_true", help="Clear existing chunks first")
    args = p.parse_args()
    result = ingest_directory(args.path, limit=args.limit, reset=args.reset)
    print(json.dumps({"status": "done", **result}, indent=2))


if __name__ == "__main__":
    main()
