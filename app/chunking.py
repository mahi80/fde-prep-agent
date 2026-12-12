from __future__ import annotations

import re

HEADING = re.compile(r"^(#{1,3})\s+(.*)$")


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Split a document into a flat metadata dict and its body.

    Only simple ``key: value`` lines are understood; that is enough for the
    corpus format and keeps PyYAML out of the dependency list.
    """
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text

    meta: dict[str, str] = {}
    for line in text[3:end].splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip().lower()] = value.strip().strip('"').strip("'")
    return meta, text[end + 4 :].lstrip("\n")


def chunk_markdown(text: str, max_chars: int = 1200, overlap_chars: int = 150) -> list[str]:
    """Heading-aware chunking: paragraphs are packed under a char budget and
    every chunk keeps its section heading so a retrieved chunk is readable on
    its own. Long paragraphs are split on word boundaries with a small overlap.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    overlap_chars = max(0, min(overlap_chars, max_chars // 3))

    chunks: list[str] = []
    for heading, body in _sections(text):
        prefix = f"{heading}\n\n" if heading else ""
        budget = max(50, max_chars - len(prefix))
        for piece in _pack(body, budget, overlap_chars):
            chunk = f"{prefix}{piece}".strip()
            if chunk:
                chunks.append(chunk)
    return chunks


def _sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in text.splitlines():
        match = HEADING.match(line.strip())
        if match:
            sections.append((line.strip(), []))
        else:
            sections[-1][1].append(line)
    return [(heading, "\n".join(lines).strip()) for heading, lines in sections if lines or heading]


def _pack(body: str, budget: int, overlap: int) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()]
    out: list[str] = []
    current = ""
    for paragraph in paragraphs:
        for piece in _split_paragraph(paragraph, budget, overlap):
            candidate = f"{current}\n\n{piece}" if current else piece
            if len(candidate) <= budget:
                current = candidate
            else:
                if current:
                    out.append(current)
                current = piece
    if current:
        out.append(current)
    return out


def _split_paragraph(text: str, budget: int, overlap: int) -> list[str]:
    if len(text) <= budget:
        return [text]
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = start + budget
        if end >= len(text):
            pieces.append(text[start:].strip())
            break
        cut = text.rfind(" ", start + int(budget * 0.6), end)
        if cut <= start:
            cut = end
        pieces.append(text[start:cut].strip())
        start = max(cut - overlap, start + 1)
    return [piece for piece in pieces if piece]
