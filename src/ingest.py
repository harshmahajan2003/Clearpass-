"""Ingest Markdown, TXT, HTML, PDF, and JSON files from knowledge_base/ into the HybridStore."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None  # type: ignore[assignment]

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None  # type: ignore[assignment]

from src.chunker import ChunkRecord, chunk_markdown
from src.config import KB_DIR, SUPPORTED_EXTENSIONS, ensure_directories, get_settings
from src.store import HybridStore


def _html_to_markdown(html: str) -> tuple[str, str]:
    """Extract clean readable text (preserving headings, code, and tables) from HTML."""
    if BeautifulSoup is None:
        raise RuntimeError("beautifulsoup4 is required for HTML ingestion. Run: pip install beautifulsoup4")
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
        tag.decompose()

    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    lines: list[str] = []

    main = soup.find("main") or soup.find("article") or soup.body or soup
    for el in main.descendants:
        name = getattr(el, "name", None)
        if not name:
            continue
        if name in ("h1", "h2", "h3", "h4"):
            level = int(name[1])
            txt = el.get_text(" ", strip=True)
            if txt:
                lines.append(f"\n{'#' * level} {txt}\n")
        elif name == "pre":
            code = el.get_text("\n", strip=True)
            if code:
                lines.append(f"\n```\n{code}\n```\n")
        elif name == "table":
            rows = el.find_all("tr")
            for r_idx, tr in enumerate(rows):
                cells = [c.get_text(" ", strip=True).replace("|", "/") for c in tr.find_all(["th", "td"])]
                if cells:
                    lines.append("| " + " | ".join(cells) + " |")
                    if r_idx == 0:
                        lines.append("| " + " | ".join("---" for _ in cells) + " |")
            lines.append("")
        elif name == "li" and not el.find_parent("table"):
            txt = el.get_text(" ", strip=True)
            if txt:
                lines.append(f"- {txt}")
        elif name == "p" and not el.find_parent(["table", "li"]):
            txt = el.get_text(" ", strip=True)
            if txt:
                lines.append(f"\n{txt}\n")

    body = "\n".join(lines).strip()
    if len(body) < 80:
        body = main.get_text("\n", strip=True)
    return title, body


def _read_file_to_chunks(path: Path, kb_dir: Path, max_chars: int, overlap: int) -> list[ChunkRecord]:
    ext = path.suffix.lower()
    if ext in (".md", ".markdown", ".txt"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        return chunk_markdown(text, path, kb_dir, max_chars=max_chars, overlap=overlap)

    if ext in (".html", ".htm"):
        raw = path.read_text(encoding="utf-8", errors="ignore")
        title, md_body = _html_to_markdown(raw)
        extra = {"title": title} if title else None
        return chunk_markdown(md_body, path, kb_dir, max_chars=max_chars, overlap=overlap, extra_meta=extra)

    if ext == ".pdf":
        if PdfReader is None:
            raise RuntimeError("pypdf is required for PDF ingestion. Run: pip install pypdf")
        reader = PdfReader(str(path))
        records: list[ChunkRecord] = []
        for page_idx, page in enumerate(reader.pages, start=1):
            try:
                page_text = (page.extract_text() or "").strip()
            except Exception:
                page_text = ""
            if len(page_text) < 25:
                continue
            records.extend(
                chunk_markdown(
                    page_text,
                    path,
                    kb_dir,
                    max_chars=max_chars,
                    overlap=overlap,
                    page_num=page_idx,
                )
            )
        return records

    if ext == ".json":
        raw = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        text = json.dumps(raw, indent=2, ensure_ascii=False)
        return chunk_markdown(text, path, kb_dir, max_chars=max_chars, overlap=overlap)

    return []


def ingest_all(
    kb_dir: Path = KB_DIR,
    rebuild: bool = False,
    store: HybridStore | None = None,
    compute_dense: bool = True,
) -> dict[str, int]:
    """Scan knowledge_base/ and incrementally index changed/new files."""
    ensure_directories()
    settings = get_settings()
    store = store or HybridStore()

    if rebuild:
        store.clear()

    seen_docs: set[str] = set()
    updated_files = 0
    skipped_files = 0
    total_chunks_written = 0

    files = sorted(
        p
        for p in kb_dir.rglob("*")
        if p.is_file()
        and p.suffix.lower() in SUPPORTED_EXTENSIONS
        and p.name.lower() != "readme.md"
        and not p.name.startswith(".")
    )

    for path in files:
        rel_path = path.relative_to(kb_dir).as_posix()
        seen_docs.add(rel_path)
        st = path.stat()
        if not rebuild:
            prev = store.get_file_state(rel_path)
            if prev and prev == (st.st_mtime, st.st_size):
                skipped_files += 1
                continue

        records = _read_file_to_chunks(
            path,
            kb_dir,
            max_chars=settings.max_chunk_chars,
            overlap=settings.chunk_overlap_chars,
        )
        written = store.upsert_document(
            doc_path=rel_path,
            mtime=st.st_mtime,
            size=st.st_size,
            records=records,
            compute_dense=compute_dense,
        )
        updated_files += 1
        total_chunks_written += written

    # Remove orphaned docs deleted from disk
    removed_files = 0
    for existing in store.list_indexed_files():
        if existing not in seen_docs:
            store.delete_document(existing)
            removed_files += 1

    return {
        "updated_files": updated_files,
        "skipped_files": skipped_files,
        "removed_files": removed_files,
        "chunks_written": total_chunks_written,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Index ClearPass knowledge base into SQLite HybridStore.")
    parser.add_argument("--rebuild", action="store_true", help="Clear and rebuild the entire index from scratch.")
    parser.add_argument("--no-dense", action="store_true", help="Skip external API embeddings and use offline lexical hybrid only.")
    args = parser.parse_args()

    result = ingest_all(rebuild=args.rebuild, compute_dense=not args.no_dense)
    stats = HybridStore().stats()
    print(f"Ingestion complete: {result}")
    print(f"Index stats: {stats}")


if __name__ == "__main__":
    main()
