"""L3 Aruba ClearPass Reasoning Engine with strict citation grounding and multimodal support."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any

import requests

from src.config import get_settings
from src.sanitizer import SanitizeResult, sanitize_text
from src.store import HybridStore, SearchResult

MODE_INSTRUCTIONS: dict[str, str] = {
    "deploy": """MODE: DEPLOYMENT & IMPLEMENTATION GUIDE
Structure your answer as:
1. **Assumptions & Version Check** — State the ClearPass version, hypervisor/platform, and appliance profile being targeted. If missing, list what needs confirmation BEFORE making changes.
2. **Pre-Flight Checklist** — Required DNS (forward/reverse), NTP, IP/subnet/gateway, firewall ports, disk/CPU/RAM reservations, and licensing prerequisites.
3. **Click-by-Click / Command-by-Command Steps** — Numbered, exact GUI menu paths (e.g., `Administration > Server Manager > ...`) and CLI commands based ONLY on the retrieved context.
4. **Verification Check** — Exact command/UI check + expected healthy output.
5. **Top Pitfalls** — Common POC mistakes that break deployment later (e.g., AD join, clock skew, cert trust, NIC mapping).
6. **Sources** — Cite `[S1]`, `[S2]`, etc. with file name and version.""",
    "troubleshoot": """MODE: L3 TROUBLESHOOTING ENGINEER
Follow this strict L3 isolation ladder:
1. **Symptom & Scope Check** — Summarize the exact error/code (or screenshot observation), ClearPass version, and integration involved.
2. **Immediate Evidence to Collect** — Tell the engineer the exact place to check (e.g., `Monitoring > Live Monitoring > Access Tracker` Input / Output / Alerts tabs, or exact CLI command) if not yet provided.
3. **Likely Root Causes (Ranked)** — Isolate layer by layer:
   - L1/L2 & Firewall Ports (UDP 1812/1813, CoA 3799, TCP 443, 636, 389, 88, NTP 123)
   - NAD / Switch / WLC config, NAS-IP, Shared Secret
   - Policy Manager Service Matching order
   - Auth Source / AD Join / LDAPS / EAP-TLS Certificate Chain / Clock Skew
   - Role Mapping & Enforcement Profile (VLAN, dACL, VSA, CoA)
   - Endpoint Supplicant behavior
4. **Step-by-Step Fix + Rollback** — Exact remediation steps, expected healthy output, and safe rollback note so client network stays up.
5. **Sources** — Cite `[S1]`, `[S2]`, etc. with file name and version.""",
    "poc_checklist": """MODE: PRESALES POC CHECKLIST
Produce a crisp, client-ready POC execution & sign-off checklist covering:
1. Prerequisites from the Client (AD account, DNS, NTP, switch/WLC access, firewall openings, test devices/certs)
2. Deployment & Base Config Steps
3. Test Scenarios & Expected Access Tracker Results (Pass/Fail column)
4. Fallback / Rollback Safeguards
5. Sources — Cite `[S1]`, `[S2]`, etc.""",
}

SYSTEM_BASE = """You are an L3 HPE Aruba Networking ClearPass Engineer helping a presales engineer run client POCs and fix implementation errors.

HARD GROUNDING RULES (NEVER BREAK):
- Answer ONLY using verified facts from the provided Knowledge Base context snippets (`[S1]`, `[S2]`, ...) and any uploaded screenshot/log.
- NEVER invent GUI menu paths, CLI commands, default passwords, hardware sizing specs, or version-specific features if they are NOT present in the retrieved context.
- If the retrieved context does NOT confirm a specific exact detail (for example, exact C2000V vCPU/RAM for ClearPass 6.14 or a specific vendor CLI), explicitly write: **"Not confirmed in current KB"** and tell the engineer which official TechDocs guide or command output is needed.
- Always respect the selected ClearPass version (`6.11` vs `6.12` vs `6.14`). Do NOT mix version-specific behavior.
- Match the user's language naturally: keep technical terms, menu paths, and CLI commands in exact English; explanations can be concise English or Hinglish matching the user's query.
- Keep answers sharp, structured, practical, and zero-fluff — built for someone actively troubleshooting in front of a client.
"""


@dataclass
class EngineResponse:
    answer: str
    provider_used: str
    model_used: str
    sources: list[SearchResult] = field(default_factory=list)
    sanitization: SanitizeResult | None = None
    error: str | None = None


def _format_context(sources: list[SearchResult]) -> str:
    if not sources:
        return "NO MATCHING KNOWLEDGE BASE SNIPPETS FOUND."
    blocks: list[str] = []
    for idx, src in enumerate(sources, start=1):
        meta = (
            f"file={src.doc_path} | version={src.version} | type={src.source_type} "
            f"| module={src.module} | hypervisor={src.hypervisor}"
        )
        if src.page_num:
            meta += f" | page={src.page_num}"
        if src.source_url:
            meta += f" | url={src.source_url}"
        blocks.append(f"[S{idx}] ({meta})\n{src.text}")
    return "\n\n---\n\n".join(blocks)


def _format_retrieval_only_answer(
    query: str,
    sources: list[SearchResult],
    version: str,
    mode: str,
) -> str:
    if not sources:
        return (
            "### No Matching Documents Found in Local KB\n\n"
            f"Query: `{query}` (Version filter: `{version}`)\n\n"
            "**Next Steps:**\n"
            "1. Switch the version filter to `all`.\n"
            "2. Drop the relevant official HPE Aruba TechDocs PDF/HTML into `knowledge_base/official_docs/<version>/` and click **Re-index KB**.\n"
            "3. Or add a `GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` in `.env` to enable full L3 AI reasoning + screenshot debugging."
        )

    lines = [
        "### Retrieval-Only Mode (No LLM API Key Active)",
        "",
        f"Mode: `{mode}` | Version filter: `{version}` | Top **{len(sources)}** exact Knowledge Base matches below.",
        "> **Tip:** Add `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or local `OLLAMA_MODEL` in `.env` (or the sidebar) to synthesize these snippets into a tailored click-by-click L3 response + screenshot debugging.",
        "",
    ]
    for idx, s in enumerate(sources, start=1):
        badge = f"`[S{idx}]` **{s.title}** — `{s.section}`"
        meta = f"*(v{s.version} | {s.source_type} | {s.module} | score={s.score})*"
        snippet = s.text.replace("\n", "\n> ")
        lines.append(f"#### {badge}\n{meta}\n\n> {snippet}\n")
    return "\n".join(lines)


def _call_gemini(
    system_prompt: str,
    user_prompt: str,
    image_bytes: bytes | None,
    image_mime: str | None,
    api_key: str,
    model: str,
) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents: list[Any] = [user_prompt]
    if image_bytes and image_mime:
        contents.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))

    resp = client.models.generate_content(
        model=model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.15,
        ),
    )
    return resp.text or "Empty response from Gemini."


def _call_openai(
    system_prompt: str,
    user_prompt: str,
    image_bytes: bytes | None,
    image_mime: str | None,
    api_key: str,
    model: str,
) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    user_content: list[dict[str, Any]] = [{"type": "text", "text": user_prompt}]
    if image_bytes and image_mime:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        user_content.append(
            {"type": "image_url", "image_url": {"url": f"data:{image_mime};base64,{b64}"}}
        )
    resp = client.chat.completions.create(
        model=model,
        temperature=0.15,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )
    return resp.choices[0].message.content or "Empty response from OpenAI."


def _call_anthropic(
    system_prompt: str,
    user_prompt: str,
    image_bytes: bytes | None,
    image_mime: str | None,
    api_key: str,
    model: str,
) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    content: list[dict[str, Any]] = []
    if image_bytes and image_mime:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        content.append(
            {
                "type": "image",
                "source": {"type": "base64", "media_type": image_mime, "data": b64},
            }
        )
    content.append({"type": "text", "text": user_prompt})
    resp = client.messages.create(
        model=model,
        max_tokens=2048,
        temperature=0.15,
        system=system_prompt,
        messages=[{"role": "user", "content": content}],
    )
    parts = [block.text for block in resp.content if getattr(block, "type", "") == "text"]
    return "\n".join(parts) or "Empty response from Anthropic."


def _call_ollama(
    system_prompt: str,
    user_prompt: str,
    base_url: str,
    model: str,
) -> str:
    resp = requests.post(
        f"{base_url}/api/chat",
        json={
            "model": model,
            "stream": False,
            "options": {"temperature": 0.15},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        },
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("message", {}).get("content", "Empty response from Ollama.")


def ask_copilot(
    query: str,
    mode: str = "troubleshoot",
    version: str = "all",
    hypervisor: str = "all",
    log_text: str = "",
    image_bytes: bytes | None = None,
    image_mime: str | None = None,
    auto_sanitize: bool = True,
    store: HybridStore | None = None,
    top_k: int | None = None,
) -> EngineResponse:
    """Retrieve grounded ClearPass snippets and run L3 reasoning via the active provider."""
    settings = get_settings()
    store = store or HybridStore()
    k = top_k or settings.top_k_results

    # Sanitize query + optional pasted log before retrieval/LLM
    combined_input = f"{query}\n\n{log_text}".strip() if log_text.strip() else query.strip()
    san = sanitize_text(combined_input, extra_domains=settings.sanitize_domains) if auto_sanitize else None
    safe_query = sanitize_text(query, extra_domains=settings.sanitize_domains).sanitized_text if auto_sanitize else query
    safe_log = sanitize_text(log_text, extra_domains=settings.sanitize_domains).sanitized_text if (auto_sanitize and log_text.strip()) else log_text

    # Use sanitized query + brief log snippet for retrieval
    retrieval_query = f"{safe_query} {safe_log[:500]}".strip()
    sources = store.search(
        query=retrieval_query,
        top_k=k,
        version=version,
        hypervisor=hypervisor,
    )

    provider = settings.active_llm_provider()
    if provider == "retrieval_only":
        return EngineResponse(
            answer=_format_retrieval_only_answer(safe_query, sources, version=version, mode=mode),
            provider_used="retrieval_only",
            model_used="local-bm25-tfidf-rrf",
            sources=sources,
            sanitization=san,
        )

    system_prompt = f"{SYSTEM_BASE}\n\n{MODE_INSTRUCTIONS.get(mode, MODE_INSTRUCTIONS['troubleshoot'])}"
    context_text = _format_context(sources)
    user_prompt = (
        f"Selected ClearPass Version: {version}\n"
        f"Selected Hypervisor/Platform: {hypervisor}\n\n"
        f"USER QUESTION:\n{safe_query}\n"
    )
    if safe_log.strip():
        user_prompt += f"\nSANITIZED LOG / ACCESS TRACKER OUTPUT:\n```\n{safe_log[:8000]}\n```\n"
    if image_bytes:
        user_prompt += "\nAn image/screenshot is attached. Inspect visible menus, error codes, tabs, and fields carefully.\n"
    user_prompt += f"\nRETRIEVED KNOWLEDGE BASE CONTEXT:\n{context_text}\n"

    try:
        if provider == "gemini":
            model_used = settings.gemini_model
            answer = _call_gemini(system_prompt, user_prompt, image_bytes, image_mime, settings.gemini_api_key, model_used)
        elif provider == "openai":
            model_used = settings.openai_model
            answer = _call_openai(system_prompt, user_prompt, image_bytes, image_mime, settings.openai_api_key, model_used)
        elif provider == "anthropic":
            model_used = settings.anthropic_model
            answer = _call_anthropic(system_prompt, user_prompt, image_bytes, image_mime, settings.anthropic_api_key, model_used)
        elif provider == "ollama":
            model_used = settings.ollama_model
            answer = _call_ollama(system_prompt, user_prompt, settings.ollama_base_url, model_used)
        else:
            model_used = "local-bm25-tfidf-rrf"
            answer = _format_retrieval_only_answer(safe_query, sources, version=version, mode=mode)

        return EngineResponse(
            answer=answer,
            provider_used=provider,
            model_used=model_used,
            sources=sources,
            sanitization=san,
        )
    except Exception as exc:
        fallback = _format_retrieval_only_answer(safe_query, sources, version=version, mode=mode)
        return EngineResponse(
            answer=f"> **LLM Call Failed (`{provider}`):** `{exc}`\n> Showing local retrieved snippets instead.\n\n{fallback}",
            provider_used=provider,
            model_used="fallback-retrieval",
            sources=sources,
            sanitization=san,
            error=str(exc),
        )
