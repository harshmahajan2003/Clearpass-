"""Structure-aware chunking and ClearPass metadata extraction."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

VERSION_PATTERN = re.compile(r"\b(6\.14|6\.12|6\.11|6\.10|6\.9)\b")
ERROR_CODE_PATTERN = re.compile(
    r"(?:\b(?:error|err|code|event)\s*(?:code)?\s*[:#-]?\s*(\d{2,5})\b|\b(CoA-NAK|Access-Reject|EAP-Failure|STATUS_[A-Z_]+)\b)",
    re.IGNORECASE,
)

MODULE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "deployment": ("ova", "ovf", "vhdx", "qcow2", "deploy", "hypervisor", "esxi", "hyper-v", "nutanix", "appadmin", "sizing", "c1000v", "c2000v", "c3000v", "clabv"),
    "ad_ldaps": ("active directory", "ldaps", "ldap", "domain join", "kerberos", "spn", "netbios", "port 636", "port 389", "dc ", "mschapv2"),
    "eap_tls": ("eap-tls", "eap-peap", "peap", "certificate", "ca ", "ocsp", "crl", "tlsv1.3", "pkcs", "san ", "eku", "radius server cert"),
    "radius_coa": ("coa", "disconnect", "3799", "1812", "1813", "shared secret", "nas-ip", "dacl", "vlan", "vsa", "rfc 3576", "rfc 5176"),
    "guest": ("guest", "captive portal", "mac caching", "webauth", "sponsor", "self-registration", "smtp", "sms"),
    "onguard": ("onguard", "posture", "health check", "dissolvable", "persistent agent", "remediation"),
    "onboard": ("onboard", "scep", "mdm", "intune", "jamf", "byod", "provisioning"),
    "cluster": ("cluster", "publisher", "subscriber", "replication", "standby", "failover", "vip", "database sync"),
    "tacacs": ("tacacs", "49", "shell", "privilege", "device administration", "cmd-arg"),
    "licensing": ("license", "evaluation", "eval", "platform license", "access license", "subscription"),
    "troubleshooting": ("access tracker", "troubleshoot", "error code", "event viewer", "packet capture", "raddebug", "debug", "symptom", "root cause"),
}

HYPERVISOR_KEYWORDS: dict[str, tuple[str, ...]] = {
    "vmware": ("vmware", "esxi", "vcenter", "ova", "ovf", "thick provision", "thin provision"),
    "hyperv": ("hyper-v", "hyperv", "vhdx", "vhd"),
    "kvm": ("kvm", "qemu", "qcow2", "libvirt"),
    "nutanix": ("nutanix", "ahv", "prism"),
    "aws": ("aws", "ec2", "ami"),
    "azure": ("azure", "managed disk"),
    "hardware": ("c1000", "c2000", "c3000", "dl360", "ilo", "physical appliance"),
}


@dataclass
class ChunkRecord:
    chunk_id: str
    doc_path: str
    title: str
    section: str
    text: str
    version: str = "all"
    module: str = "general"
    hypervisor: str = "all"
    source_type: str = "official_doc"
    source_url: str = ""
    error_codes: list[str] = field(default_factory=list)
    page_num: int | None = None


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse lightweight YAML-like frontmatter block if present."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, parts[2].lstrip()


def infer_version(path: Path, text: str, frontmatter: dict[str, str]) -> str:
    if frontmatter.get("version"):
        v = frontmatter["version"].lower().strip()
        if v in ("6.14", "6.12", "6.11", "6.10", "all"):
            return v
    path_str = path.as_posix()
    for candidate in ("6.14", "6.12", "6.11", "6.10"):
        if f"/{candidate}/" in path_str or f"_{candidate}" in path_str or f"-{candidate}" in path_str:
            return candidate
    matches = VERSION_PATTERN.findall(text[:800])
    if len(set(matches)) == 1:
        return matches[0]
    return "all"


def infer_source_type(path: Path, frontmatter: dict[str, str]) -> str:
    if frontmatter.get("source_type"):
        return frontmatter["source_type"].lower().strip()
    path_str = path.as_posix().lower()
    if "field_notes" in path_str:
        return "field_note"
    if "runbooks" in path_str:
        return "runbook"
    if "release" in path_str:
        return "release_notes"
    return "official_doc"


def infer_module(text: str, frontmatter: dict[str, str]) -> str:
    if frontmatter.get("module"):
        return frontmatter["module"].lower().strip()
    lower = text.lower()
    scores: dict[str, int] = {}
    for module, keywords in MODULE_KEYWORDS.items():
        score = sum(lower.count(kw) for kw in keywords)
        if score > 0:
            scores[module] = score
    if not scores:
        return "general"
    return max(scores, key=scores.get)


def infer_hypervisor(text: str, frontmatter: dict[str, str]) -> str:
    if frontmatter.get("hypervisor"):
        return frontmatter["hypervisor"].lower().strip()
    lower = text.lower()
    scores: dict[str, int] = {}
    for hv, keywords in HYPERVISOR_KEYWORDS.items():
        score = sum(lower.count(kw) for kw in keywords)
        if score > 0:
            scores[hv] = score
    if not scores:
        return "all"
    # If multiple hypervisors are heavily discussed in one chunk, mark all
    top = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    if len(top) > 1 and top[1][1] >= max(2, top[0][1] * 0.6):
        return "all"
    return top[0][0]


def extract_error_codes(text: str) -> list[str]:
    found: set[str] = set()
    for m in ERROR_CODE_PATTERN.finditer(text):
        val = m.group(1) or m.group(2)
        if val:
            found.add(val.strip())
    return sorted(found)


def _split_long_block(block: str, max_chars: int, overlap: int) -> list[str]:
    """Split a long section while trying to keep tables and code fences intact."""
    block = block.strip()
    if len(block) <= max_chars:
        return [block] if block else []

    # Split by double newline into paragraphs/tables/fences
    units: list[str] = []
    current: list[str] = []
    in_fence = False
    for line in block.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            current.append(line)
            continue
        if not in_fence and not line.strip():
            if current:
                units.append("\n".join(current))
                current = []
        else:
            current.append(line)
    if current:
        units.append("\n".join(current))

    chunks: list[str] = []
    buf = ""
    for unit in units:
        if not buf:
            buf = unit
        elif len(buf) + 2 + len(unit) <= max_chars:
            buf = f"{buf}\n\n{unit}"
        else:
            chunks.append(buf)
            tail = buf[-overlap:].lstrip() if overlap > 0 and len(buf) > overlap else ""
            # Avoid starting overlap mid-table broken line unless needed
            if "\n" in tail:
                tail = tail.split("\n", 1)[1]
            buf = f"{tail}\n\n{unit}".strip() if tail else unit

        # If a single unit still exceeds max_chars, hard slice cleanly at line boundary
        while len(buf) > max_chars:
            cut = buf.rfind("\n", 0, max_chars)
            if cut < max_chars // 2:
                cut = max_chars
            chunks.append(buf[:cut].strip())
            buf = buf[max(0, cut - overlap) :].strip()

    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def chunk_markdown(
    text: str,
    doc_path: Path,
    base_dir: Path,
    max_chars: int = 1800,
    overlap: int = 200,
    page_num: int | None = None,
    extra_meta: dict[str, str] | None = None,
) -> list[ChunkRecord]:
    """Split Markdown/plain text by headings while preserving breadcrumbs, tables, and CLI blocks."""
    fm, body = parse_frontmatter(text)
    if extra_meta:
        merged = {**fm, **{k: v for k, v in extra_meta.items() if v}}
        fm = merged

    rel_path = (
        doc_path.relative_to(base_dir).as_posix()
        if doc_path.is_relative_to(base_dir)
        else doc_path.name
    )
    title = fm.get("title") or doc_path.stem.replace("_", " ").replace("-", " ").title()
    doc_version = infer_version(doc_path, body, fm)
    source_type = infer_source_type(doc_path, fm)
    source_url = fm.get("source_url", "")

    # Parse into heading sections
    heading_stack: list[tuple[int, str]] = []
    sections: list[tuple[str, str]] = []
    buf: list[str] = []
    in_fence = False

    def flush() -> None:
        content = "\n".join(buf).strip()
        if content:
            breadcrumb = " > ".join(h for _, h in heading_stack) or title
            sections.append((breadcrumb, content))
        buf.clear()

    for line in body.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            buf.append(line)
            continue
        if not in_fence:
            m = re.match(r"^(#{1,4})\s+(.+?)\s*$", line)
            if m:
                flush()
                level = len(m.group(1))
                heading_text = m.group(2).strip()
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, heading_text))
                continue
        buf.append(line)
    flush()

    if not sections and body.strip():
        sections.append((title, body.strip()))

    records: list[ChunkRecord] = []
    idx = 0
    for section_name, section_body in sections:
        pieces = _split_long_block(section_body, max_chars=max_chars, overlap=overlap)
        for piece in pieces:
            if len(piece.strip()) < 25:
                continue
            chunk_text = f"[{title} | {section_name}]\n{piece.strip()}"
            digest = hashlib.sha1(f"{rel_path}|{page_num}|{idx}|{chunk_text[:120]}".encode("utf-8")).hexdigest()[:16]
            records.append(
                ChunkRecord(
                    chunk_id=digest,
                    doc_path=rel_path,
                    title=title,
                    section=section_name,
                    text=chunk_text,
                    version=doc_version if doc_version != "all" else infer_version(doc_path, piece, fm),
                    module=infer_module(f"{section_name}\n{piece}", fm),
                    hypervisor=infer_hypervisor(f"{section_name}\n{piece}", fm),
                    source_type=source_type,
                    source_url=source_url,
                    error_codes=extract_error_codes(f"{section_name}\n{piece}"),
                    page_num=page_num,
                )
            )
            idx += 1
    return records
