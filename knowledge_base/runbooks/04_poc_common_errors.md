---
title: "Common ClearPass POC Errors & Fast Triage Checklist"
version: all
module: troubleshooting
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# Common ClearPass POC Errors & Fast Triage Checklist

> Replace or supplement these quick triage checks with version-specific official Release Notes and your own solved Field Notes (`Save Field Note` tab).

## 1. Access-Reject / Error in `Access Tracker` Right After Service Match
- **Check:** Did the request match the intended Service, or fall through to a catch-all deny service?
- **Check:** Inspect `Alerts` tab for exact error code and authentication source message.
- **Check:** Confirm the user/device format matches what the auth source expects (e.g., `sAMAccountName` vs `userPrincipalName` vs `host/`).

## 2. CoA-NAK / Dynamic VLAN Change Not Applied
- **Symptom:** Guest captive portal or OnGuard posture completes, but endpoint remains in pre-auth VLAN/role.
- **Check:**
  1. **UDP/TCP 3799** open from ClearPass to NAD IP.
  2. CoA / RFC 3576 dynamic authorization enabled on switch/WLC.
  3. **Shared secret** matches exactly on both ClearPass and NAD.
  4. RADIUS **Accounting (UDP 1813)** is arriving — NAD/ClearPass needs session identifiers (`Acct-Session-Id` / `Calling-Station-Id`).
  5. Confirm whether NAD expects `CoA-Request` vs `Disconnect-Request`.

## 3. LDAPS / Active Directory Authentication Failures
- **Check:** Verify **NTP (UDP 123)** time sync between ClearPass and Domain Controller.
- **Check:** Verify DNS forward (A) and reverse (PTR) resolution for both ClearPass and DCs.
- **Check:** For **LDAPS (TCP 636)**, verify the AD Root/Intermediate CA certificate is imported into ClearPass trust store and the DC cert matches the hostname used in the Auth Source config.
- **Check:** Verify bind account password has not expired or locked out.

## 4. EAP-TLS / EAP-PEAP Certificate Warnings or Drops
- **Check:** Does the client device trust the **CA chain** that signed the ClearPass **RADIUS server certificate**?
- **Check:** Confirm the RADIUS server cert has not expired and contains valid SAN/FQDN matching what endpoints validate.
- **Check:** For **ClearPass 6.14**, remember TLSv1.3 EAP-TLS and Post-Quantum Cryptography readiness changes exist — verify client OS supplicant compatibility against the 6.14 Release Notes.

## 5. Missing Hardware / Software Update Access
- **Check:** Verify outbound **TCP 443** connectivity to `clearpass.arubanetworks.com` (and proxy config if client uses one).
- **Check:** Use the HPE Networking Support Portal (`https://support.hpe.com/`) for offline patch/image downloads when POC labs have no internet access.
