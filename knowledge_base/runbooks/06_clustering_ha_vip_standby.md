---
title: "ClearPass Clustering, High Availability, Standby Publisher & VIP (UCARP)"
version: all
module: cluster
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Clustering, HA, Standby Publisher & VIP Guide

## Architecture Roles
- **Publisher:** Master read-write configuration database. If Publisher goes down, admins **cannot** change configs, edit endpoints, or add guest accounts — **however existing Subscribers continue processing active authentications** using their local replicated DB cache.
- **Subscriber:** Read-only copy of the configuration database; handles live RADIUS / TACACS+ / Guest / OnGuard traffic and replicates runtime state/Insight data.
- **Standby Publisher:** A designated Subscriber kept synchronized to take over as Publisher automatically or manually during a Publisher outage.

## Required Inter-Node Cluster Ports
| Port | Protocol | Purpose |
| :--- | :--- | :--- |
| **443** | TCP | Inter-node HTTPS, API calls, UI, runtime cache/state replication |
| **5432** | TCP | SSL-encrypted PostgreSQL database replication (Publisher <-> Subscriber) |
| **5433** | TCP | PostgreSQL Insight database / `tipsLogDb` |
| **7432** | TCP | Cluster database diagnostics / replication helpers |
| **1194** | TCP/UDP | Inter-node tunnel / secure communication (when used) |
| **123** | UDP | NTP time sync (mandatory — clock drift breaks DB replication & tokens!) |

## Standby Publisher vs Virtual IP (VIP / UCARP)
| Mechanism | Purpose | Failover Speed | Key Requirement / Limit |
| :--- | :--- | :--- | :--- |
| **Virtual IP (VIP via UCARP)** | Rapid client-facing RADIUS / TACACS+ HA (NADs point to VIP) | **~1 second** | **Layer-2 ONLY!** Nodes sharing a VIP MUST sit in the **same L2 broadcast domain/subnet** (multicast/broadcast heartbeat). Cannot stretch across L3 WAN natively. |
| **Standby Publisher** | Administrative plane / Publisher database recovery | **~8–9 minutes** (auto-promotion) | Health-checked over TCP `443`; delay prevents split-brain. |

*Best Practice Design:* Combine **BOTH** — use a **VIP** (fast ~1s RADIUS failover) AND a **Standby Publisher** (automated control-plane recovery).

## Cluster Build & Troubleshooting Checklist
1. **Certificates First:** ClearPass **6.8+** strictly requires valid **trusted HTTPS and Database certificates** between nodes before forming or replicating a cluster.
2. **Low Latency:** Keep inter-node RTT low (ideally **< 10–20 ms**) for healthy PostgreSQL (`5432`) replication.
3. **DNS & NTP:** Verify forward+reverse DNS and identical NTP sync across EVERY node (`show ntp`, `network nslookup`).
4. **Hyper-V / ESXi Note:** On Hyper-V enable **MAC address spoofing** on vNICs when running VIP/UCARP.
5. **Diagnostics CLI:** Run `cluster diagnostics -s` on node A and `cluster diagnostics -c <IP>` on node B; use `-p` for `pgmetrics` and `-q` to inspect hung SQL queries.
