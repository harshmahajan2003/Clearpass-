"""Client log, config, and secret sanitizer before sending data to cloud LLMs."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b|\b(?:[0-9A-Fa-f]{4}\.){2}[0-9A-Fa-f]{4}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SECRET_LINE_RE = re.compile(
    r"(?i)(\b(?:shared[-_\s]?secret|radius[-_\s]?secret|password|passwd|pwd|bind[-_\s]?password|"
    r"api[-_\s]?key|client[-_\s]?secret|token|authorization|bearer|private[-_\s]?key|passphrase)\b"
    r"\s*[:=]\s*)([^\s,;\"']+)"
)
KEY_BLOCK_RE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
    re.DOTALL,
)
BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-+/=]{16,}")


@dataclass
class SanitizeResult:
    sanitized_text: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total_redactions(self) -> int:
        return sum(self.counts.values())


def sanitize_text(
    text: str,
    extra_domains: tuple[str, ...] = (),
    mask_ips: bool = True,
    mask_macs: bool = True,
    mask_emails: bool = True,
) -> SanitizeResult:
    """Redact sensitive client identifiers consistently while preserving network topology hints."""
    if not text:
        return SanitizeResult(sanitized_text="", counts={})

    counts: dict[str, int] = {}
    out = text

    def inc(key: str, n: int = 1) -> None:
        counts[key] = counts.get(key, 0) + n

    # 1. Private key blocks
    key_matches = KEY_BLOCK_RE.findall(out)
    if key_matches:
        out = KEY_BLOCK_RE.sub("<REDACTED_PRIVATE_KEY>", out)
        inc("private_key", len(key_matches))

    # 2. Bearer tokens
    def _sub_bearer(m: re.Match[str]) -> str:
        inc("bearer_token")
        return f"{m.group(1)}<REDACTED_TOKEN>"

    out = BEARER_RE.sub(_sub_bearer, out)

    # 3. Secret/password key=value pairs
    def _sub_secret(m: re.Match[str]) -> str:
        val = m.group(2)
        if val.startswith("<REDACTED"):
            return m.group(0)
        inc("secret_or_password")
        return f"{m.group(1)}<REDACTED>"

    out = SECRET_LINE_RE.sub(_sub_secret, out)

    # 4. Emails / UPNs
    if mask_emails:
        email_map: dict[str, str] = {}

        def _sub_email(m: re.Match[str]) -> str:
            val = m.group(0).lower()
            if val not in email_map:
                email_map[val] = f"<USER_{len(email_map) + 1}@REDACTED_DOMAIN>"
                inc("email_or_upn")
            return email_map[val]

        out = EMAIL_RE.sub(_sub_email, out)

    # 5. Custom client domains
    for idx, domain in enumerate(extra_domains, start=1):
        d = domain.strip()
        if not d:
            continue
        dom_re = re.compile(re.escape(d), re.IGNORECASE)
        matches = dom_re.findall(out)
        if matches:
            out = dom_re.sub(f"<CLIENT_DOMAIN_{idx}>", out)
            inc("client_domain", len(matches))

    # 6. MAC addresses
    if mask_macs:
        mac_map: dict[str, str] = {}

        def _sub_mac(m: re.Match[str]) -> str:
            raw = m.group(0).lower()
            if raw not in mac_map:
                mac_map[raw] = f"<MAC_{len(mac_map) + 1}>"
                inc("mac_address")
            return mac_map[raw]

        out = MAC_RE.sub(_sub_mac, out)

    # 7. IPv4 addresses (preserve localhost, subnet masks, and distinguish private vs public)
    if mask_ips:
        ip_map: dict[str, str] = {}

        def _sub_ip(m: re.Match[str]) -> str:
            raw = m.group(0)
            try:
                addr = ipaddress.IPv4Address(raw)
            except ValueError:
                return raw
            # Keep loopback, unspecified, and common subnet masks so troubleshooting stays clear
            if raw in ("127.0.0.1", "0.0.0.0", "255.255.255.255") or raw.startswith("255."):
                return raw
            if raw not in ip_map:
                label = "PRIVATE_IP" if addr.is_private else "PUBLIC_IP"
                ip_map[raw] = f"<{label}_{len(ip_map) + 1}>"
                inc("ipv4_address")
            return ip_map[raw]

        out = IPV4_RE.sub(_sub_ip, out)

    return SanitizeResult(sanitized_text=out, counts=counts)
