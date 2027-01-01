---
title: "ClearPass 6.14 Virtual Appliance Requirements, Cloud & Key Release Notes"
version: 6.14
module: deployment
hypervisor: vmware
source_type: official_doc
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass 6.14 Virtual Appliance Requirements & Release Highlights

**Release Type:** Long Support Release (LSR) — Initial Release: May 27, 2026.
*(Note: ClearPass 6.13 was skipped; HPE Aruba Networking moved directly from 6.12 to 6.14.)*

## Key ClearPass 6.14 Differences vs 6.11 / 6.12
- **Post-Quantum Cryptography (PQC) Readiness & EAP-TLS with TLSv1.3.**
- **Nutanix AHV** hypervisor support added.
- **Fingerprint Database Numbering:** Shifts to a `3.xxx` sequence (6.11 and 6.12 use `2.xxx`).
- **JAMF MDM Integration:** Native JAMF integration transitions to **ClearPass Extensions** for updated JAMF APIs.
- **Microsoft Azure:** Requires **Generation 2 VM** deployment.
- **AWS:** Check official 6.14 Installation Guide for AMI/CLI variations and EBS volume requirements.

## Virtual Appliance Sizing Table (VMware ESXi)

| Appliance Profile | vCPU (Reserved) | RAM | Minimum Disk Space | Recommended Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **CLABV** | 4 vCPUs | 6 GB | 400 GB | Training, configuration testing, and demonstrations |
| **C1000V** | 8 vCPUs | 8 GB | 1,000 GB (1 TB) | Performance/scale testing or small production (C1000 equivalent) |
| **C2000V** | 8 vCPUs | 16 GB | 1,000 GB (1 TB) | Mid-size production (C2000 / C2010 equivalent) |
| **C3000V** | 24 vCPUs | 64 GB | 1,800 GB (1.8 TB) | Large enterprise production (C3000 / C3010 equivalent) |

## Critical VMware ESXi Deployment Rules
1. **Reserve vCPU and RAM** on the ESXi host for predictable RADIUS performance.
2. **Thick Provisioning** strongly recommended for database I/O consistency.
3. **At least 2 Gigabit vNICs** mapped to Management (`eth0`) and Data (`eth1`).
4. **Add Secondary Virtual Hard Disk** matching target profile size (400 GB / 1 TB / 1.8 TB) to the base OVF template (~20 GB default volume) **before** powering on and picking the appliance profile.
