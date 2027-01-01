"""Save solved client POC errors as structured Field Notes and immediately re-index."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from src.config import FIELD_NOTES_DIR, ensure_directories
from src.ingest import ingest_all


def _slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return s[:60] or "poc_note"


def save_field_note(
    title: str,
    version: str,
    module: str,
    hypervisor: str,
    integration: str,
    error_code: str,
    symptom: str,
    root_cause: str,
    fix_steps: str,
    verify_cmd: str,
    auto_index: bool = True,
) -> Path:
    """Create a structured Markdown field note under knowledge_base/field_notes/."""
    ensure_directories()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{_slug(title)}.md"
    path = FIELD_NOTES_DIR / filename

    safe_title = title.strip().replace('"', "'")
    content = (
        "---\n"
        f'title: "{safe_title}"\n'
        f"version: {version or 'all'}\n"
        f"module: {module or 'troubleshooting'}\n"
        f"hypervisor: {hypervisor or 'all'}\n"
        "source_type: field_note\n"
        "---\n\n"
        f"# {title.strip()}\n\n"
        f"- **Date Logged:** {datetime.now().strftime('%Y-%m-%d')}\n"
        f"- **ClearPass Version:** {version or 'all'}\n"
        f"- **Integration / Vendor:** {integration.strip() or 'N/A'}\n"
        f"- **Error Code / Alert:** {error_code.strip() or 'N/A'}\n\n"
        "## Symptom\n"
        f"{symptom.strip()}\n\n"
        "## Root Cause\n"
        f"{root_cause.strip()}\n\n"
        "## Exact Fix Steps\n"
        f"{fix_steps.strip()}\n\n"
        "## Verification Command / Check\n"
        "```\n"
        f"{verify_cmd.strip() or 'Check Monitoring > Live Monitoring > Access Tracker for Accept status.'}\n"
        "```\n"
    )
    path.write_text(content, encoding="utf-8")

    if auto_index:
        ingest_all()
    return path
