---
title: "L3 ClearPass Troubleshooting Ladder & Access Tracker Workflow"
version: all
module: troubleshooting
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# L3 ClearPass Troubleshooting Ladder

When any authentication, Guest, OnGuard, or TACACS+ failure occurs during a client POC, **never guess blindly**. Isolate layer by layer from bottom to top.

## Step 1 — Pin the Scope
Always collect:
- ClearPass Version & Patch (e.g., `6.11.x`, `6.12.x`, `6.14.x`)
- Appliance topology (Standalone vs Publisher/Subscriber cluster)
- NAD / Switch / WLC vendor and firmware
- Auth method (`802.1X EAP-TLS`, `EAP-PEAP MSCHAPv2`, `MAC Auth`, `Guest WebAuth`, `TACACS+`)
- Endpoint OS (Windows 11, macOS, iOS, Android, IoT)

## Step 2 — Read Access Tracker First
Navigate to **`Monitoring > Live Monitoring > Access Tracker`** (verify exact path if customized).
Open the failed request row and inspect ALL tabs:
1. **Summary:** Request Status (`ACCEPT`, `REJECT`, `TIMEOUT`), Error Code, Alerts, Service Name matched.
2. **Input:**
   - `RADIUS:IETF:NAS-IP-Address` — Does it match the NAD entry configured in ClearPass?
   - `RADIUS:IETF:User-Name` — Is it `host/pc.domain.com` (machine auth), `DOMAIN\user`, `user@domain.com`, or a MAC address?
   - `RADIUS:IETF:Service-Type` / `Calling-Station-Id` / `Called-Station-Id`.
3. **Output:**
   - Which **Roles** were mapped?
   - Which **Enforcement Profile** fired?
   - What RADIUS attributes (VLAN, dACL, VSA) were returned to the switch/AP?
4. **Alerts:** Exact error messages (certificate validation, AD timeout, shared secret mismatch, no matching service).

## Step 3 — Layer-by-Layer Isolation Matrix
1. **Layer A — Nothing appears in Access Tracker:**
   - Check NAD IP/FQDN routing to ClearPass Mgmt/Data IP.
   - Check firewall permits **UDP 1812** (RADIUS Auth) and **UDP 1813** (RADIUS Acct).
   - Confirm NAD is added under ClearPass **Network Devices** with matching IP and **Shared Secret**.
   - Run packet capture / check NAD debug logs to verify RADIUS packets actually leave the switch/WLC.
2. **Layer B — Request hits Access Tracker, matches WRONG or NO Service:**
   - Check Service evaluation order (top-down first match wins).
   - Verify exact Service rule conditions (SSID, `NAS-Port-Type`, `Service-Type`, `NAS-IP`, authentication method).
3. **Layer C — Authentication Source / Certificate Failure:**
   - **AD / LDAP:** Verify TCP **389** (LDAP) or **636** (LDAPS), DNS resolution, NTP sync (**UDP 123**), service account / AD join status, and LDAPS trusted CA chain.
   - **EAP-TLS / PEAP:** Verify RADIUS server certificate validity, CA chain trust on endpoint, EKU, SAN, and CRL/OCSP reachability.
4. **Layer D — ACCEPT in Access Tracker, but Client Still Fails / Wrong VLAN:**
   - Check returned Enforcement attributes (VLAN ID, dACL syntax, vendor-specific attributes).
   - Check **Switch/WLC configuration** (does the VLAN exist, is dACL supported/syntax valid, is dynamic auth / CoA enabled?).
   - For Guest/OnGuard/role changes mid-session, verify **CoA / Disconnect port 3799 (UDP/TCP)** is allowed and matches the NAD shared secret.
5. **Layer E — Endpoint Supplicant Issues:**
   - Verify client supplicant settings (EAP method, validate server cert checkbox, CA trust, user vs machine auth).

## Safe POC Change Rule
- Always record the original value before modifying a Service, Enforcement Policy, or NAD setting so you can roll back cleanly in front of the client.
