---
title: "ClearPass 6.12 Virtual Appliance Requirements & VMware ESXi Deployment"
version: 6.12
module: deployment
hypervisor: vmware
source_type: official_doc
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass 6.12 Virtual Appliance System Requirements & Deployment Notes

**Release Type:** Short Support Release (SSR) — Initial Release: December 6, 2023.
**Important Compatibility Note:** ClearPass 6.12 is the final major release supporting legacy Windows client/server operating systems (such as Windows 7, 8, 2008/2012) and the late support window for TLS 1.0/1.1 usages.

## Virtual Appliance Sizing Table (VMware ESXi)

| Appliance Profile | vCPU (Reserved) | RAM | Minimum Disk Space | Recommended Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **CLABV** | 4 vCPUs | 6 GB | 400 GB | Training, configuration testing, and demonstrations |
| **C1000V** | 8 vCPUs | 8 GB | 1,000 GB (1 TB) | Performance/scale testing or small production (C1000 equivalent) |
| **C2000V** | 8 vCPUs | 16 GB | 1,000 GB (1 TB) | Mid-size production (C2000 / C2010 equivalent) |
| **C3000V** | 24 vCPUs | 64 GB | 1,800 GB (1.8 TB) | Large enterprise production (C3000 / C3010 equivalent) |

*Note: On some fresh deployments, initial RAM allocation may default higher (e.g., 16 GB for C1000V/C2000V); adjust only according to the official profile requirement if needed.*

## Critical VMware ESXi Deployment Rules
1. **CPU & Memory Reservation:** Always **reserve** the allocated vCPUs and RAM on the ESXi host. Overcommitting causes degraded RADIUS authentication response times.
2. **Thick Provisioning:** Use **Thick Provisioning** (Lazy Zeroed or Eager Zeroed) for optimal database performance.
3. **Storage IOPS:** ClearPass requires continuous, sustained high data I/O rate for its internal database — avoid slow burstable shared storage.
4. **Network Interfaces:** Provide at least **2 Gigabit virtual switched ports** (vNICs) mapped to Management (`eth0`) and Data (`eth1`) port groups.
5. **Secondary Hard Disk Requirement:** The base OVF template deploys with a minimal disk volume (e.g., ~20 GB). You **must add a secondary virtual hard disk** matching your target profile size (e.g., 400 GB for CLABV, 1,000 GB for C1000V/C2000V, 1,800 GB for C3000V) **before** powering on and selecting the appliance profile in the initial wizard.
