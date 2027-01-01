"""Streamlit Web UI for Aruba ClearPass L3 Copilot."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from src.config import (
    KB_DIR,
    OFFICIAL_DOCS_DIR,
    SUPPORTED_HYPERVISORS,
    SUPPORTED_VERSIONS,
    ensure_directories,
    get_settings,
)
from src.engine import ask_copilot
from src.fetch_docs import fetch_url_to_kb
from src.field_notes import save_field_note
from src.ingest import ingest_all
from src.sanitizer import sanitize_text
from src.store import HybridStore

ensure_directories()

st.set_page_config(
    page_title="ClearPass L3 Copilot",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Load Streamlit Community Cloud secrets into env if configured (safe no-op locally)
try:
    for _k in ("LLM_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "SANITIZE_DOMAINS"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass

# Clean spacing so tabs never clip under Streamlit's fixed top header bar
st.markdown(
    """
    <style>
    .block-container { padding-top: 3.6rem !important; padding-bottom: 2.5rem; }
    .stTabs [data-baseweb="tab-list"] { gap: 0.5rem; margin-top: 0.25rem; }
    .stTabs [data-baseweb="tab"] { padding: 0.45rem 0.9rem; }
    .stAlert { border-radius: 0.6rem; }
    .badge {
        display: inline-block;
        padding: 0.18rem 0.6rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        background: #1f2937;
        color: #f9fafb;
        margin-right: 0.35rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_store() -> HybridStore:
    store = HybridStore()
    if store.stats()["total_chunks"] == 0:
        ingest_all(store=store, compute_dense=False)
    return store


store = get_store()

# --- Sidebar ---
with st.sidebar:
    st.title("🛡️ ClearPass L3 Copilot")
    st.caption("Presales POC & L3 Troubleshooting Workbench")

    st.subheader("Context Filters")
    version = st.selectbox("ClearPass Version", options=list(SUPPORTED_VERSIONS), index=0)
    hypervisor = st.selectbox("Hypervisor / Platform", options=list(SUPPORTED_HYPERVISORS), index=0)
    mode_label = st.radio(
        "Assistant Mode",
        options=["L3 Troubleshoot", "Deploy / Config", "POC Checklist"],
        index=0,
    )
    mode_map = {
        "L3 Troubleshoot": "troubleshoot",
        "Deploy / Config": "deploy",
        "POC Checklist": "poc_checklist",
    }
    mode = mode_map[mode_label]

    auto_sanitize = st.toggle("Auto-sanitize logs/queries", value=True, help="Redacts IPs, MACs, emails, passwords, shared secrets, and private keys.")

    st.divider()
    st.subheader("LLM Provider (Session Override)")
    provider_choice = st.selectbox(
        "Provider",
        options=["auto", "gemini", "openai", "anthropic", "ollama", "retrieval_only"],
        index=0,
    )
    os.environ["LLM_PROVIDER"] = provider_choice

    if provider_choice == "gemini":
        key_in = st.text_input("GEMINI_API_KEY", value=os.getenv("GEMINI_API_KEY", ""), type="password")
        if key_in:
            os.environ["GEMINI_API_KEY"] = key_in
    elif provider_choice == "openai":
        key_in = st.text_input("OPENAI_API_KEY", value=os.getenv("OPENAI_API_KEY", ""), type="password")
        if key_in:
            os.environ["OPENAI_API_KEY"] = key_in
    elif provider_choice == "anthropic":
        key_in = st.text_input("ANTHROPIC_API_KEY", value=os.getenv("ANTHROPIC_API_KEY", ""), type="password")
        if key_in:
            os.environ["ANTHROPIC_API_KEY"] = key_in
    elif provider_choice == "ollama":
        model_in = st.text_input("OLLAMA_MODEL", value=os.getenv("OLLAMA_MODEL", "llama3.1:8b"))
        os.environ["OLLAMA_MODEL"] = model_in

    active_settings = get_settings()
    active_provider = active_settings.active_llm_provider()
    embed_provider = active_settings.active_embed_provider() or "offline (BM25 + TF-IDF)"
    st.info(f"**Active LLM:** `{active_provider}`\n\n**Search Mode:** `{embed_provider}`")

    st.divider()
    stats = store.stats()
    st.subheader("Knowledge Base")
    c1, c2 = st.columns(2)
    c1.metric("Docs", stats["total_docs"])
    c2.metric("Chunks", stats["total_chunks"])
    if stats["dense_chunks"] > 0:
        st.caption(f"Dense vector chunks: {stats['dense_chunks']}")

    if st.button("Re-index KB", use_container_width=True):
        with st.spinner("Scanning & indexing knowledge_base/..."):
            res = ingest_all(store=store)
        st.success(f"Updated: {res['updated_files']} | Skipped: {res['skipped_files']} | Removed: {res['removed_files']}")
        st.rerun()

# --- Main Tabs ---
st.markdown("### 🛡️ Aruba ClearPass L3 Copilot")
tab_chat, tab_sanitize, tab_note, tab_kb = st.tabs(
    ["💬 L3 Copilot", "🔒 Log Sanitizer", "📝 Save Field Note", "📚 Knowledge Base"]
)

with tab_chat:
    st.markdown(
        f"<span class='badge'>Version: {version}</span>"
        f"<span class='badge'>Platform: {hypervisor}</span>"
        f"<span class='badge'>Mode: {mode_label}</span>",
        unsafe_allow_html=True,
    )
    st.write("")

    if "history" not in st.session_state:
        st.session_state["history"] = []

    with st.expander("Attach Access Tracker log / CLI output / screenshot (optional)", expanded=False):
        log_input = st.text_area(
            "Paste Access Tracker / event viewer / raddebug / switch debug output",
            height=130,
            placeholder="Paste raw logs here — auto-sanitizer will mask client IPs, secrets, MACs, and emails before sending.",
        )
        uploaded_img = st.file_uploader(
            "Upload ClearPass GUI or Access Tracker screenshot (PNG/JPG/WEBP)",
            type=["png", "jpg", "jpeg", "webp"],
        )

    prompt_col, btn_col = st.columns([5, 1])
    with prompt_col:
        query = st.text_input(
            "Ask an implementation question or describe your POC error",
            placeholder="e.g., VMware ESXi par ClearPass 6.12 kaise deploy karun?  OR  CoA-NAK / port 3799 error on guest login",
            label_visibility="collapsed",
        )
    with btn_col:
        ask_clicked = st.button("Ask L3", type="primary", use_container_width=True)

    # Quick example chips
    st.caption("Quick try (A-to-Z):")
    qcols = st.columns(3)
    quick_queries = [
        "Hyper-V KVM Nutanix AWS Azure deploy ClearPass",
        "Cisco C9300 AOS-CX Juniper Mist RadSec 2083",
        "Cluster VIP UCARP Standby Publisher port 5432",
    ]
    for col, qq in zip(qcols, quick_queries):
        if col.button(qq, use_container_width=True):
            query = qq
            ask_clicked = True
    qcols2 = st.columns(3)
    quick_queries2 = [
        "Error 215 TLS session error Access Tracker",
        "TACACS+ Entra ID SAML Intune Graph API",
        "Guest MAC caching OnGuard 25427 OnBoard SCEP",
    ]
    for col, qq in zip(qcols2, quick_queries2):
        if col.button(qq, use_container_width=True):
            query = qq
            ask_clicked = True

    if ask_clicked and query.strip():
        img_bytes = uploaded_img.getvalue() if uploaded_img else None
        img_mime = uploaded_img.type if uploaded_img else None
        with st.spinner("Searching KB & running L3 reasoning..."):
            resp = ask_copilot(
                query=query.strip(),
                mode=mode,
                version=version,
                hypervisor=hypervisor,
                log_text=log_input,
                image_bytes=img_bytes,
                image_mime=img_mime,
                auto_sanitize=auto_sanitize,
                store=store,
            )
        st.session_state["history"].insert(0, {"query": query.strip(), "response": resp})

    if st.session_state["history"]:
        for i, item in enumerate(st.session_state["history"]):
            resp = item["response"]
            st.markdown("---")
            st.markdown(f"**You:** {item['query']}")
            if resp.sanitization and resp.sanitization.total_redactions > 0:
                st.caption(
                    f"🔒 Redacted before processing: {resp.sanitization.counts}"
                )
            st.markdown(resp.answer)
            with st.expander(
                f"View {len(resp.sources)} Retrieved Sources (`{resp.provider_used}` / `{resp.model_used}`)",
                expanded=(i == 0 and resp.provider_used != "retrieval_only"),
            ):
                for s_idx, s in enumerate(resp.sources, start=1):
                    st.markdown(
                        f"**`[S{s_idx}]` {s.title}** — `{s.section}`  \n"
                        f"*`{s.doc_path}` | v{s.version} | {s.source_type} | {s.module} | score={s.score}*"
                    )
                    st.code(s.text, language="markdown")
    else:
        st.info(
            "Ask any ClearPass deployment, port/firewall, or troubleshooting question above. "
            "Add your official HPE Aruba TechDocs PDFs in the **Knowledge Base** tab for exact version-locked hardware tables and GUI menus."
        )

with tab_sanitize:
    st.subheader("Client Log & Config Sanitizer")
    st.write("Mask IPs, MAC addresses, emails/UPNs, passwords, shared secrets, bearer tokens, private keys, and client domains before sharing logs.")
    raw_log = st.text_area("Paste raw client log or config", height=220)
    custom_domains = st.text_input(
        "Extra client domains to redact (comma-separated)",
        value=",".join(get_settings().sanitize_domains),
        placeholder="clientcorp.local, example.com",
    )
    if st.button("Sanitize Now", type="primary"):
        doms = tuple(d.strip() for d in custom_domains.split(",") if d.strip())
        res = sanitize_text(raw_log, extra_domains=doms)
        st.success(f"Total redactions applied: **{res.total_redactions}** {res.counts}")
        st.code(res.sanitized_text, language="text")

with tab_note:
    st.subheader("Save Solved POC Error → Instant KB Upgrade")
    st.write("Har client POC me jo real error solve ho, usko yahan save karo — ye turant searchable Markdown field note ban jayega.")
    with st.form("field_note_form"):
        fn_title = st.text_input("Issue Title *", placeholder="e.g., Error 215 AD Join Failure on Cisco C9300 POC")
        c1, c2, c3 = st.columns(3)
        fn_version = c1.selectbox("ClearPass Version", ["6.14", "6.12", "6.11", "all"], index=1)
        fn_module = c2.selectbox(
            "Module",
            ["troubleshooting", "deployment", "ad_ldaps", "eap_tls", "radius_coa", "guest", "onguard", "onboard", "cluster", "tacacs", "licensing"],
        )
        fn_hv = c3.selectbox("Hypervisor", list(SUPPORTED_HYPERVISORS))
        fn_integration = st.text_input("Switch / WLC / Vendor Integration", placeholder="e.g., Cisco C9300 IOS-XE 17.9 + AD")
        fn_error = st.text_input("Error Code / Access Tracker Alert", placeholder="e.g., Error 215 / CoA-NAK")
        fn_symptom = st.text_area("Symptom *", height=80)
        fn_root = st.text_area("Root Cause *", height=80)
        fn_fix = st.text_area("Exact Fix Steps *", height=120)
        fn_verify = st.text_area("Verification Command / Check", height=70)
        submitted = st.form_submit_button("Save & Index Field Note", type="primary")

    if submitted:
        if not (fn_title.strip() and fn_symptom.strip() and fn_root.strip() and fn_fix.strip()):
            st.error("Title, Symptom, Root Cause, and Fix Steps are required.")
        else:
            saved_path = save_field_note(
                title=fn_title,
                version=fn_version,
                module=fn_module,
                hypervisor=fn_hv,
                integration=fn_integration,
                error_code=fn_error,
                symptom=fn_symptom,
                root_cause=fn_root,
                fix_steps=fn_fix,
                verify_cmd=fn_verify,
                auto_index=True,
            )
            st.success(f"Saved & indexed: `{saved_path.relative_to(KB_DIR).as_posix()}`")
            st.rerun()

with tab_kb:
    st.subheader("Knowledge Base Manager")
    stats = store.stats()
    col_a, col_b, col_c = st.columns(3)
    col_a.json({"by_version": stats["by_version"]})
    col_b.json({"by_source_type": stats["by_source"]})
    col_c.json({"by_module": stats["by_module"]})

    st.markdown("### Upload Official Docs (PDF / HTML / MD / TXT / JSON)")
    up_ver = st.selectbox("Target Version Folder", ["6.14", "6.12", "6.11"], index=1, key="up_ver")
    uploaded_files = st.file_uploader(
        "Drop downloaded HPE Aruba TechDocs files here",
        type=["pdf", "html", "htm", "md", "txt", "json"],
        accept_multiple_files=True,
    )
    if uploaded_files and st.button("Save & Index Uploaded Docs", type="primary"):
        target_dir = OFFICIAL_DOCS_DIR / up_ver
        target_dir.mkdir(parents=True, exist_ok=True)
        saved_names: list[str] = []
        for uf in uploaded_files:
            dest = target_dir / Path(uf.name).name
            dest.write_bytes(uf.getvalue())
            saved_names.append(dest.name)
        with st.spinner("Indexing uploaded files..."):
            res = ingest_all(store=store)
        st.success(f"Saved {len(saved_names)} file(s): {', '.join(saved_names)} | Index updated: {res['updated_files']}")
        st.rerun()

    st.markdown("### Fetch a Public TechDocs URL")
    st.caption("Only use public, non-login-gated URLs (e.g., `arubanetworking.hpe.com/techdocs/...`).")
    url_col, ver_col, btn_u = st.columns([4, 1, 1])
    doc_url = url_col.text_input("Public URL", placeholder="https://arubanetworking.hpe.com/techdocs/...")
    url_ver = ver_col.selectbox("Version", ["6.14", "6.12", "6.11"], index=1, key="url_ver")
    if btn_u.button("Fetch & Index"):
        if doc_url.strip():
            with st.spinner("Fetching page & indexing..."):
                try:
                    saved = fetch_url_to_kb(doc_url.strip(), version=url_ver, auto_index=True)
                    st.success(f"Saved & indexed: `{saved.relative_to(KB_DIR).as_posix()}`")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not fetch URL: {exc}")

    st.markdown("### Rebuild Full Index")
    if st.button("Full Clean Rebuild (Rebuild from Disk)"):
        with st.spinner("Rebuilding entire SQLite hybrid index..."):
            res = ingest_all(rebuild=True, store=store)
        st.success(f"Rebuilt! Docs updated: {res['updated_files']} | Chunks: {res['chunks_written']}")
        st.rerun()
