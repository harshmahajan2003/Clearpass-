---
title: "Multi-Vendor NAD Integration Guide (Cisco C9300, WLC 9800, Aruba AOS-CX, Instant, FortiGate, Juniper Mist)"
version: all
module: radius_coa
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# Multi-Vendor NAD Integration Guide (802.1X, MAB, CoA & RadSec)

Always add every Switch/WLC/AP/Firewall under ClearPass **`Configuration > Network > Devices`** with exact matching **IP/Subnet**, **Vendor Name**, and **Shared Secret**.

---

## 1. Cisco Catalyst C9300 (IOS-XE Wired)
```cisco
radius server ClearPass
 address ipv4 <CLEARPASS_IP> auth-port 1812 acct-port 1813
 key <SharedSecret>
aaa group server radius RADIUS_SERVERS
 server name ClearPass
aaa authentication dot1x default group RADIUS_SERVERS
aaa authorization network default group RADIUS_SERVERS
aaa accounting update periodic 10
aaa accounting dot1x default start-stop group RADIUS_SERVERS
```
**CoA / Dynamic Auth:**
- Ensure **UDP 3799** is allowed inbound to C9300 and CoA is enabled on the RADIUS server profile.
- **Enforcement Attributes:** `Tunnel-Type`, `Tunnel-Medium-Type`, `Tunnel-Private-Group-ID` (VLAN), and `Cisco-AVPair` (e.g., `url-redirect`, `acl`).
- **MAC Format Nuance:** Cisco typically sends `aabb.cc00.1122` (dot-separated). Check ClearPass MAC normalization rules if MAB lookups fail.

---

## 2. Cisco Catalyst 9800 WLC (IOS-XE Wireless)
- Configure ClearPass RADIUS Auth (`1812`) & Acct (`1813`) under **`Configuration > Security > AAA`**.
- **RFC 5176 CoA:** Enabled automatically with the RADIUS server profile; verify firewalls allow **UDP 3799**.
- On WLAN: WPA2/WPA3-Enterprise + MAC Filtering when doing profiling/MAB fallback workflows.

---

## 3. Aruba AOS-CX (Wired Edge)
```ostext
radius-server host <CLEARPASS_IP> key plaintext <SharedSecret> auth-port 1812 acct-port 1813 das client <CLEARPASS_IP> secret plaintext <SharedSecret>
aaa authentication port-access client-protocol dot1x
aaa authentication port-access client-protocol mab
aaa authentication port-access dot1x authenticator element
aaa authentication port-access mab element
```
- **Crucial:** AOS-CX requires explicit **`das client <CLEARPASS_IP> secret ...`** (Dynamic Authorization Server / CoA over **UDP 3799**) so it accepts disconnect/CoA packets from ClearPass.
- **Enforcement Attributes:** Aruba VSAs (`Aruba-User-Role`) or standard VLAN attributes.

---

## 4. Aruba Instant (Virtual Controller / APs)
- Add ClearPass Auth (`1812`) and Acct (`1813`) under **`Security > Authentication Servers`**.
- WLAN: WPA2/WPA3-Enterprise pointing to ClearPass profile.
- Natively supports **RFC 3799 CoA** for dynamic role transitions (e.g., Guest splash -> authenticated role).

---

## 5. Fortinet FortiGate (Firewall / VPN / Context)
- **External RADIUS for SSL-VPN / IPsec:** Point FortiGate remote RADIUS server to ClearPass (`UDP 1812/1813`).
- **Context / Telemetry:** FortiGate can send RADIUS Accounting or Syslog/API telemetry to ClearPass, and ClearPass can share profiling tags back to FortiGate as a Context Server.
- Check MAC format (`aa-bb-cc-00-11-22` or `aabbcc001122`) against ClearPass Endpoint normalization.

---

## 6. Juniper Mist (APs & EX Switches — RADIUS & RadSec TCP 2083)
### Traditional RADIUS
- Open **UDP 1812/1813** between Mist APs/EX switches and ClearPass.
- Add EX switch IPs and AP subnets under **`Configuration > Network > Devices`** with Vendor = **Juniper** (or Generic).

### RadSec (RADIUS over TLS — TCP 2083 mTLS)
1. Export **Mist Organization CA certificate** -> import into ClearPass **Trust Store** (enabled for *RadSec* / *Client Authentication*).
2. Export **ClearPass RadSec server certificate** (or its issuing CA) -> upload to Mist Dashboard: **`Organization > Settings > RadSec Certificate`**.
3. **SNI Check:** In Mist WLAN RadSec settings, **Server Name** MUST match the **SAN or CN** of the ClearPass RadSec server certificate.

### Juniper EX Wired 802.1X / MAB Troubleshooting
- **Infinite `Access-Challenge` loops (especially EX4400 Virtual Chassis):** Large EAP-TLS / EAP-TEAP cert chains hitting **MTU / fragmentation** limits — check path MTU and fragmentation/MSS clamping.
- **`Request from Unknown NAD`:** Verify exact source IP/subnet + shared secret in ClearPass Network Devices.
- **Service categorization failed:** Ensure Service rules match `Radius:Juniper:Juniper-User-Group` or standard IETF attributes (do not apply rigid Cisco-only VSA filters).
