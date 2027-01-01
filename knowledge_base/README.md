# Knowledge Base Directory Guide

Drop your official HPE Aruba Networking ClearPass documents here, then run `python -m src.ingest` (or click **Re-index KB** inside the web app).

## Official Documentation Links

- **HPE Aruba Networking TechDocs Portal:** https://arubanetworking.hpe.com/techdocs/
- **ClearPass 6.x.x Release Notes:** https://www.arubanetworks.com/techdocs/ClearPass/CP_ReleaseNotes_6.x.x/Default.htm
- **Airheads Community ClearPass Master Index:** https://community.arubanetworks.com/discussion/clearpass-docs-configuration-integration-guides-solution-guides-release-notes-user-guides

## Why Can't Automated Scripts Scrape `arubanetworking.hpe.com/techdocs/`?
HPE's TechDocs portal returns **HTTP 403** to automated HTTP scripts/bots. Do **not** try to bypass it with scrapers. Simply open the public guide in your normal browser, save/export as **PDF or HTML**, and drop it into `knowledge_base/official_docs/<version>/` (or upload via the **Knowledge Base** tab in the app) — it indexes cleanly and stays 100% private & local!

## Recommended PDFs / HTMLs to Place Under `official_docs/<version>/`

### `official_docs/6.14/`, `official_docs/6.12/`, `official_docs/6.11/`
- Installation Guide (hypervisor sizing, OVA/VHD/QCOW2 specs)
- Deployment Guide
- Policy Manager User Guide
- Guest User Guide
- Onboard / OnGuard Guides
- Hardening Guide
- Cumulative Release Notes (known issues & fixed bugs)

## Folder Purpose

- `official_docs/<version>/` — Official docs tagged automatically with version `6.11`, `6.12`, or `6.14`.
- `runbooks/` — Baseline L3 presales playbooks included out-of-the-box.
- `field_notes/` — Auto-generated Markdown files from your solved POC issues (via the **Save Field Note** tab in the UI).
