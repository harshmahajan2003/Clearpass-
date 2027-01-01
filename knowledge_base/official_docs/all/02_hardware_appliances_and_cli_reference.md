---
title: "ClearPass Hardware Appliances (C1000, C2010, C3010) & Complete appadmin CLI Reference"
version: all
module: deployment
hypervisor: hardware
source_type: official_doc
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Hardware Appliances Specifications

| Feature / Spec | C1000 (`JZ508A`) | C2010 (`R1V81A`) | C3010 (`R1V82A`) |
| :--- | :--- | :--- | :--- |
| **Platform / Form Factor** | Unicom S-1200 R4 | HPE ProLiant DL20 Gen10 | HPE ProLiant DL360 Gen10 |
| **Target Scale** | Entry-level / Small deployments | Mid-size (~up to 10,000 concurrent sessions) | Enterprise (~up to 50,000 concurrent sessions) |
| **CPU** | Intel Atom C2758 (8 Cores, 2.40 GHz) | Intel Xeon E-2274G (4 Cores, 4.0 GHz) | Intel Xeon Gold 5118 (12 Cores, 2.3 GHz) |
| **Memory (RAM)** | 8 GB | 16 GB | 64 GB |
| **Storage / RAID** | (1) 1 TB SATA HDD (7.2K RPM) | (2) 1 TB SATA HDDs (7.2K RPM, RAID-1) | (6) 600 GB SAS HDDs (10K RPM, RAID-10) |
| **Out-of-Band Mgmt** | N/A | HPE iLO Standard (Dedicated NIC) | HPE iLO Advanced (Dedicated NIC) |
| **Power Supply** | Single Power Supply | Single PSU (Redundant optional) | Dual Hot-Plug Redundant PSUs |

---

# ClearPass `appadmin` CLI Command Reference

Connect via SSH (**TCP 22**) or serial/VM console as `appadmin`.

## Network Commands
- `network ping <IP/FQDN>` / `network ping6 <IPv6/FQDN>` — Test ICMP reachability.
- `network traceroute <IP/FQDN>` / `network traceroute6` — Trace network path.
- `network nslookup <IP/FQDN>` — Verify forward/reverse DNS records.
- `network reset` — Reset network configuration to defaults (use with caution).

## Cluster Commands (`cluster diagnostics`)
Used for troubleshooting multi-node Publisher/Subscriber replication and DB health:
- `cluster diagnostics -s` — Start diagnostics server using management IPv4 address.
- `cluster diagnostics -c <IP>` — Run diagnostics client against a peer node IP.
- `cluster diagnostics -p` — Run `pgmetrics` (PostgreSQL database metrics).
- `cluster diagnostics -r` — Reset database performance statistics.
- `cluster diagnostics -q` — Find and terminate hung/long-running SQL queries.

*(Note: ClearPass clustering uses TCP `443`, `5432`, `7432`, and `1194` depending on service/diagnostics/replication functions.)*

## Service Control Commands
- `service` — View interactive service options to **start / stop / restart** core ClearPass daemons (e.g., policy engine, RADIUS server, TACACS+ server, web/apache).
- Use `service status all` (where supported by version) to quickly spot stopped daemons during HTTP `500`/`502` or auth outages.

## Show / Health Commands
- `show version` — Current ClearPass software version and patch level.
- `show ip` — Interface IP addresses, subnet masks, default gateways.
- `show hostname` — Appliance hostname / FQDN.
- `show dns` — Configured primary & secondary DNS servers.
- `show ntp` — NTP synchronization status and time offset (check FIRST for AD/Kerberos/cluster errors!).
- `show date` — System date, time, and timezone.
- `show sysinfo` — Hardware specs, CPU/RAM utilization, uptime.
- `show license` — Installed licenses and capacity counts.
- `show fipsmode` — FIPS compliance mode status.
- `show ports` — Active interface / port status.
