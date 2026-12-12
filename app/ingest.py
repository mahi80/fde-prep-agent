from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from app.chunking import chunk_markdown, parse_front_matter
from app.config import get_settings
from app.db import Database
from app.embeddings import Embedder, FastEmbedder


def ingest(corpus_dir: str | Path, db: Database, embedder: Embedder, batch_size: int = 32) -> dict[str, int]:
    root = Path(corpus_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {root}")

    stats = {"documents": 0, "updated": 0, "skipped": 0, "chunks": 0}
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root)
        if any(part.startswith("_") or part == "private" for part in relative.parts):
            continue

        raw = path.read_text(encoding="utf-8")
        meta, body = parse_front_matter(raw)
        chunks = chunk_markdown(body)
        if not chunks:
            continue

        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        document_id = db.upsert_document(
            path=relative.as_posix(),
            title=meta.get("title") or _fallback_title(body, path),
            round_=meta.get("round") or None,
            topic=meta.get("topic") or None,
            source=meta.get("source") or None,
            content=body,
            content_hash=digest,
        )
        if document_id is None:
            stats["skipped"] += 1
            continue

        vectors: list[list[float]] = []
        for start in range(0, len(chunks), batch_size):
            vectors.extend(embedder.embed(chunks[start : start + batch_size]))
        db.insert_chunks(document_id, chunks, vectors)

        stats["documents"] += 1
        stats["updated"] += 1
        stats["chunks"] += len(chunks)

    return stats


def _fallback_title(body: str, path: Path) -> str:
    for line in body.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return path.stem.replace("-", " ").title()


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the study corpus into pgvector.")
    parser.add_argument("--corpus", default=None, help="Corpus directory (defaults to CORPUS_DIR)")
    parser.add_argument(
        "--reset", action="store_true", help="Delete all documents and chunks before ingesting"
    )
    args = parser.parse_args()

    settings = get_settings()
    db = Database(settings.database_url, settings.embed_dim)
    try:
        db.migrate()
        if args.reset:
            db.reset_corpus()
        embedder = FastEmbedder(settings.embed_model)
        stats = ingest(args.corpus or settings.corpus_dir, db, embedder)
        print(f"Ingested {stats['documents']} docs, {stats['chunks']} chunks "
              f"({stats['skipped']} unchanged).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
