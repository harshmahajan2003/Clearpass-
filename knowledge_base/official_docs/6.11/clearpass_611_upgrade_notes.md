---
title: "ClearPass 6.11 Release & Upgrade Critical Notes"
version: 6.11
module: deployment
hypervisor: all
source_type: official_doc
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass 6.11 Release & Upgrade Critical Notes

**Release Type:** Long Support Release (LSR) — cumulative patches up to 6.11.16.

## Critical Upgrade / Fresh Install Requirement
Because ClearPass 6.11 migrated to a **new underlying base OS**, switched from **BIOS to UEFI**, and updated partition layouts for **STIG compliance**:
- **Direct in-place upgrades from 6.10.x or 6.9.x to 6.11 are NOT supported.**
- Required path: Take a full configuration backup, perform a **fresh installation via ISO / re-image** (or deploy fresh 6.11 VM with UEFI enabled), and restore the configuration backup.
- **Fingerprint Database:** ClearPass 6.11 uses the `2.xxx` fingerprint release sequence (same as 6.12; 6.14 moves to `3.xxx`).
