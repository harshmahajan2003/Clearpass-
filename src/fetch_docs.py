"""Polite public documentation fetcher for HPE Aruba Networking ClearPass TechDocs."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import urlparse

import requests

from src.config import OFFICIAL_DOCS_DIR, ensure_directories
from src.ingest import _html_to_markdown, ingest_all

USER_AGENT = "ClearPass-L3-Copilot/1.0 (Local Personal Presales KB)"


def _slugify(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return value[:80] or "techdoc_page"


def fetch_url_to_kb(url: str, version: str = "6.12", auto_index: bool = True) -> Path:
    """Fetch a single PUBLIC webpage and store it as clean Markdown under official_docs/<version>/."""
    ensure_directories()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    if version not in ("6.14", "6.12", "6.11"):
        version = "6.12"

    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=25)
    resp.raise_for_status()
    content_type = resp.headers.get("Content-Type", "").lower()
    if "html" not in content_type and "text" not in content_type:
        raise ValueError(f"URL returned non-text content-type ({content_type}). Download PDFs manually into knowledge_base/official_docs/{version}/")

    title, md_body = _html_to_markdown(resp.text)
    if len(md_body.strip()) < 100:
        raise ValueError(
            "Page body looks empty (possibly JavaScript-rendered or login-gated). "
            "Export/save the PDF or HTML manually from your browser into knowledge_base/official_docs/."
        )

    slug = _slugify(title or parsed.path.rsplit("/", 1)[-1])
    out_dir = OFFICIAL_DOCS_DIR / version
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{slug}.md"

    frontmatter = (
        "---\n"
        f'title: "{(title or slug).replace(chr(34), chr(39))}"\n'
        f"version: {version}\n"
        "source_type: official_doc\n"
        f'source_url: "{url}"\n'
        "---\n\n"
    )
    out_path.write_text(frontmatter + md_body, encoding="utf-8")

    if auto_index:
        ingest_all()
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch a public ClearPass TechDocs page into the local KB.")
    parser.add_argument("--url", required=True, help="Public http(s) URL to fetch.")
    parser.add_argument("--version", default="6.12", choices=["6.11", "6.12", "6.14"], help="ClearPass version tag.")
    args = parser.parse_args()

    saved = fetch_url_to_kb(args.url, version=args.version)
    print(f"Saved and indexed: {saved}")


if __name__ == "__main__":
    main()
