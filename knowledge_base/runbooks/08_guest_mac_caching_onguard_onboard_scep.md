---
title: "ClearPass Guest MAC Caching, OnGuard Posture & OnBoard SCEP Troubleshooting"
version: all
module: guest
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Guest, OnGuard & OnBoard (SCEP) Playbook

## 1. ClearPass Guest & MAC Caching
### How the Flow Works
1. Guest registers on Captive Portal -> ClearPass Guest creates account AND writes client MAC to **Endpoints Repository** (with tag/expiration).
2. Client disconnects/reconnects -> NAD sends **MAC Auth (MAB)**.
3. ClearPass matches **MAC Caching Service** -> checks **Endpoints Repository** -> grants access without showing portal again.

### Common Fixes
- **"User Not Found" / Loops Back to Captive Portal:**
  - Open **Access Tracker**. Verify Service rules check `Connection:Type EQUALS MAC-Auth` and **Endpoints Repository** is added under **Authentication Sources**.
  - Check endpoint aging / expiration settings so MACs are not purged too fast.
- **Changing Guest Email Breaks Re-Authentication:**
  - Stale `[Guest User]` attributes on the Endpoint record. Update Enforcement/Update profile to overwrite or clear old attributes on re-registration.
- **Portal Login Works but User Stuck on Splash Role:**
  - Check **CoA / Disconnect (`UDP/TCP 3799`)** from ClearPass to Switch/WLC and verify accounting (`UDP 1813`) is received.

---

## 2. ClearPass OnGuard (Posture Agent)
### How the Flow Works
OnGuard agent (Persistent or Dissolvable) inspects endpoint health (AV, firewall, disk encryption, OS patches) and sends posture tokens to ClearPass Agent Controller Service.

### Common Fixes
- **"Failed to connect to ClearPass Agent Controller Service" (Windows / macOS):**
  - Check local host firewall / network firewall isn't blocking agent communication port (typically **TCP 25427** or alternate negotiated port) + **TCP 443**.
  - Verify the correct ClearPass server **IP/FQDN** is set in the OnGuard installer profile.
  - Check **NTP sync** between endpoint and ClearPass (clock skew invalidates posture tokens).

---

## 3. ClearPass OnBoard & SCEP (BYOD Certificate Provisioning)
### How the Flow Works
User authenticates via OnBoard portal (AD / SAML / credentials) -> device downloads provisioning profile -> requests client certificate via **SCEP** (ClearPass internal CA or external Microsoft NDES/SCEP CA).

### Common Fixes
- **SCEP Challenge Password / Cert Generation Failure:**
  - Confirm SCEP URL is reachable from client/ClearPass.
  - Inspect **Windows Event Viewer** on the Microsoft **NDES** server for challenge password rejection or IIS timeout.
  - Confirm Enterprise Root & Intermediate CA certificates are imported into ClearPass **Trust List**.
  - Verify **HTTPS/OnBoard certificate** chain is trusted by mobile/laptop OS so profile download doesn't fail silently.
