---
title: "ClearPass VM Deployment Playbook (Pre-Flight, OVA, appadmin & Verification)"
version: all
module: deployment
hypervisor: vmware
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass VM Deployment Playbook

> **Important Note:** Exact vCPU, RAM, disk size, and IOPS requirements differ across ClearPass versions (`6.11`, `6.12`, `6.14`) and virtual appliance profiles (`C1000V`, `C2000V`, `C3000V`, `CLABV`). Always verify exact sizing tables in the official *Installation Guide* for your target version placed under `knowledge_base/official_docs/<version>/`.
> Note that **ClearPass 6.13** was skipped in the public major release line — HPE moved from **6.12** directly to **6.14** (which also added Nutanix AHV hypervisor support).

## Pre-Flight Checklist (Confirm Before Powering On)
1. **Hypervisor Compatibility:** Confirm exact hypervisor version supported by target ClearPass release (e.g., VMware ESXi, Hyper-V, KVM, or Nutanix AHV on 6.14).
2. **Appliance Image:** Download the official matching OVA / VHDX / QCOW2 / image from HPE Networking Support Portal (`https://support.hpe.com/`).
3. **DNS Records:** Create BOTH **Forward (A)** and **Reverse (PTR)** records for the ClearPass Management IP before AD join or clustering.
4. **NTP Server:** Ensure **UDP 123** reachability to a reliable NTP server. Clock skew breaks Active Directory / Kerberos / EAP-TLS authentication.
5. **IP Plan:**
   - Management Interface (`eth0`): IP, subnet mask, default gateway, DNS.
   - Data Interface (`eth1`): Optional/separate interface if client design separates Mgmt and RADIUS/Guest traffic.
6. **Licensing:** Confirm Platform license (or eval license for POC) + Access / Onboard / OnGuard licenses as needed.

## VMware ESXi / vCenter Deployment Steps
1. Open vCenter Client and select target **Cluster / Host**.
2. Right-click host/cluster and select **Deploy OVF Template**.
3. Choose **Local file** and select the downloaded ClearPass `.ova` image (for your target version).
4. Set VM Name and Folder, then select the target compute resource and review template details.
5. Select **Datastore** and configure disk provisioning per the target version's official *Installation Guide* (verify thick vs thin guidance and disk reservation requirements for production vs POC lab).
6. Map virtual network adapters carefully:
   - First adapter (`Management` / `eth0`) -> Management VLAN port group.
   - Second adapter (`Data` / `eth1`) -> Data/RADIUS/Guest port group (if used).
7. Power on the VM only after confirming CPU/RAM reservations match the target profile in the official *Installation Guide*.

## Initial Console Setup Wizard (`appadmin`)
1. Open the VM Console in vCenter/hypervisor.
2. Select the appliance type matching your license/profile when prompted during initial setup.
3. Configure:
   - Hostname / FQDN
   - Management IP address, Netmask, Default Gateway
   - Data Port IP (optional)
   - Primary / Secondary DNS servers
   - Primary / Secondary NTP servers and Timezone
   - Set the **`appadmin`** CLI password (default CLI administration account).
   - Note: SSH access uses **TCP 22**.
4. Wait for appliance initialization and services to start.
5. Open the Policy Manager Web UI over **HTTPS (TCP 443)**: `https://<MGMT_IP_OR_FQDN>/tips` (verify exact URL path in target version guide if redirected).

## Post-Deployment Verification Checks
1. **CLI Access:** SSH into ClearPass as `appadmin` (TCP 22).
2. **Verify Port / Interface Status:** Check `# show ports` or `# show ip` (confirm exact command availability in your version's CLI reference).
3. **Verify Time Sync & DNS:** Confirm NTP is synchronized and FQDN resolves forward and reverse.
4. **Verify Web UI & Licenses:** Log into Policy Manager Web UI over TCP 443 and confirm platform/eval license status before joining AD or adding NADs.

## Common VM Deployment Pitfalls in Client POCs
- **Missing Reverse DNS (PTR):** Causes cluster/AD issues later.
- **Blocked UDP 123 (NTP):** Causes AD join failure and EAP/Kerberos failures.
- **Wrong NIC Mapping (`eth0` vs `eth1`):** RADIUS traffic arrives on wrong interface or Web UI becomes unreachable.
- **Insufficient CPU/Disk IOPS:** Slow Web UI, failed installs, or dropped RADIUS requests under load.
- **Mixing Versions:** Deploying a `6.12` OVA while following `6.11` or `6.14` docs.
