---
title: "ClearPass Complete Ports & Firewall Matrix (RADIUS, CoA, Cluster, RadSec, AD, OnGuard, TACACS+)"
version: all
module: radius_coa
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Complete Ports & Firewall Matrix

> Always cross-check exact version-specific ports in the official *HPE Aruba Networking ClearPass Deployment Guide* / *TechDocs*.

## Master Port Matrix

| Port | Protocol | Service / Purpose | Direction / Notes |
| :--- | :--- | :--- | :--- |
| **1812** | UDP | RADIUS Authentication | NAD (Switch/AP/WLC) -> ClearPass (legacy `1645`) |
| **1813** | UDP | RADIUS Accounting | NAD -> ClearPass (legacy `1646`) |
| **3799** | TCP / UDP | RADIUS CoA / Disconnect (RFC 3576/5176) | ClearPass -> NAD (dynamic VLAN / role change / disconnect) |
| **2083** | TCP | **RadSec** (RADIUS over TLS, mTLS) | Mist/Cloud APs <-> ClearPass |
| **49** | TCP | **TACACS+** Device Administration | Switches/Routers/WLCs -> ClearPass |
| **443** | TCP | HTTPS (Web UI, Guest, OnGuard, Cluster API, Updates) | Admins/Clients/Nodes -> ClearPass; ClearPass -> `clearpass.arubanetworks.com` |
| **22** | TCP | SSH CLI (`appadmin`) | Admin -> ClearPass |
| **636** | TCP / UDP | LDAPS (LDAP over SSL) | ClearPass -> AD / LDAP |
| **3269** | TCP | Active Directory Global Catalog SSL | ClearPass -> AD GC |
| **389** | TCP | LDAP (unencrypted — avoid in prod) | ClearPass -> AD / LDAP |
| **123** | UDP | NTP Time Sync | ClearPass <-> NTP (critical for AD/Kerberos/certs/cluster) |
| **5432** | TCP | PostgreSQL Cluster DB Replication | Publisher <-> Subscriber (SSL) |
| **5433** | TCP | PostgreSQL Insight DB / `tipsLogDb` | Insight / Log DB nodes |
| **7432** | TCP | Cluster DB Diagnostics | Between cluster nodes |
| **1194** | TCP / UDP | Inter-node secure tunnel | Cluster communication (when enabled) |
| **25427** | TCP | OnGuard Agent Controller Service | Endpoint OnGuard Agent <-> ClearPass |

## Fast Isolation Cheat Sheet
- **Nothing in Access Tracker:** `UDP 1812` / routing / NAT / Unknown NAD.
- **No accounting sessions:** `UDP 1813`.
- **Guest/OnGuard stuck on splash/quarantine role:** `UDP/TCP 3799` (CoA) + NAD `das client` / RFC 5176 enabled.
- **Mist RadSec drops:** `TCP 2083` + mutual CA certs + SNI match.
- **Cluster replication broken:** `TCP 443`, `5432`, `7432`, `UDP 123` + trusted certs.
- **AD / LDAPS fail:** `TCP 636` / `3269`, `UDP 123`, CA chain trust.
- **OnGuard "Failed to connect to Agent Controller":** `TCP 25427` / `443` + client firewall + NTP.
