---
title: "ClearPass A-to-Z Multi-Platform Deployment Guide (Hyper-V, KVM, Nutanix AHV, AWS, Azure)"
version: all
module: deployment
hypervisor: all
source_type: official_doc
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Multi-Platform Deployment Guide (A-to-Z)

**Important Universal Rule:**
- **ClearPass does NOT support nested virtualization** (e.g., do not run KVM inside EC2 or Hyper-V inside Nutanix AHV for ClearPass).
- Match every virtual appliance to an equivalent sizing profile (**CLABV**, **C1000V**, **C2000V**, or **C3000V**). Always verify exact per-patch compatibility in the target version's official *Installation Guide*.

## 1. Microsoft Hyper-V Deployment (VHDX)
### Requirements
- Supported Windows Server Hyper-V role (verify exact Windows Server 2019/2022 matrix in your ClearPass 6.12 / 6.14 Installation Guide).
- **Generation 2 VM** (standard for modern deployments; 6.14 images follow newer generation standards).
- **Fixed virtual hard disks (VHD/VHDX) ONLY** — dynamically expanding disks are NOT recommended due to IOPS degradation.
- **Disable Dynamic Memory** — ClearPass requires static, dedicated, reserved memory.

### Click-by-Click Deployment Steps
1. Download the Hyper-V `.vhdx` / zip package from HPE Networking Support Portal (`https://support.hpe.com/`).
2. Open **Hyper-V Manager** -> **New > Virtual Machine**.
3. Name the VM and select **Generation 2** (matching the image format instructions).
4. Assign static RAM matching the target profile and **uncheck Use Dynamic Memory**.
5. Connect the virtual network adapter (vNIC) to the required virtual switch (VLAN-trunked if using multi-interface/zone designs).
6. Select **Use an existing virtual hard disk** and browse to the downloaded ClearPass `.vhdx`.
7. Finish the wizard, then open VM **Settings**:
   - Add a **secondary fixed virtual disk** if required by your target appliance profile.
   - Enable **MAC address spoofing** on the network adapter if using VIP/UCARP clustering.
   - Confirm Management (`eth0`) and Data (`eth1`) vNIC mapping.
8. Power on the VM, open **Connect** (console), and run the initial `appadmin` setup wizard.

---

## 2. KVM (Kernel-based Virtual Machine) Deployment (QCOW2)
### Requirements
- Enterprise Linux host running KVM/QEMU (RHEL, Rocky/CentOS, Ubuntu Server — verify exact matrix in official Installation Guide).
- Block storage with consistent sustained I/O performance.

### Step-by-Step Deployment
1. Download the KVM `qcow2` / raw image package from HPE Networking Support Portal.
2. Copy the image to your KVM storage pool (e.g., `/var/lib/libvirt/images/`).
3. Launch **virt-manager** (or CLI `virt-install`) and create a new VM.
4. Select **Import existing disk image** and point to the ClearPass `qcow2` file.
5. Assign static vCPU cores and RAM matching the target appliance profile (no memory overcommit).
6. Configure networking in **bridge mode** (e.g., `br0`) so Layer-2 traffic and RADIUS/VIP work cleanly without NAT issues.
7. Add second vNIC (`eth1` Data) and secondary data disk as required by your profile.
8. Power on and open the VM console to complete the initial setup wizard.

---

## 3. Nutanix Acropolis Hypervisor (AHV) Deployment
### Requirements
- Certified Nutanix AOS and AHV versions (supported in **ClearPass 6.14** and verify exact interoperability matrix in the official Installation Guide).

### Click-by-Click Prism Element Steps
1. Log into **Nutanix Prism Element**.
2. Open **Image Configuration** and upload the ClearPass KVM/raw disk image.
3. Go to **VM > Create VM**.
4. Enter VM Name, **vCPUs**, and static **Memory** matching your appliance profile.
5. Under **Disks**, click **Add New Disk**:
   - Type: **VM Disk**
   - Operation: **CLONE FROM IMAGE**
   - Select the uploaded ClearPass image.
   - **Bus Type:** Set to **SCSI** or **SATA** per the target image template instructions.
6. Add any required secondary data disk matching your profile size.
7. Add network adapter(s) (**NIC**) attached to the correct VLAN-tagged virtual network(s) (`eth0` Mgmt, `eth1` Data).
8. Save, **Power On** the VM, open **Launch Console**, and run the initial setup wizard.

---

## 4. Amazon Web Services (AWS) Deployment (EC2 / AMI)
### Requirements
- Official HPE Aruba Networking ClearPass AMI from **AWS Marketplace**.
- EC2 Instance Type matched to appliance tier (e.g., `t3` / `m5` / `c5` families per official 6.12/6.14 AWS guide; verify EBS volume requirements).

### Step-by-Step Deployment
1. Log into **AWS Management Console** -> **AWS Marketplace**.
2. Search **Aruba ClearPass Policy Manager** and select version (`6.12` or `6.14`).
3. Click **Continue to Subscribe** -> **Continue to Configuration**.
4. Pick your target **Region** and launch method (CloudFormation or Direct EC2 Launch).
5. Configure **Instance Details**:
   - Instance size matching profile.
   - **VPC & Subnet** selection.
   - **Security Group** rules: allow required ports (UDP `1812`/`1813`, CoA `3799`, TCP `443`, `22`, LDAPS `636`, NTP `123`, cluster `5432`, etc.).
6. Attach an **Elastic IP (EIP)** if public reachability is needed (e.g., cloud integrations or guest portals).
7. Select/create SSH key pair and click **Launch**.
8. Connect via SSH using the key pair to complete initial appliance bootstrapping.

---

## 5. Microsoft Azure Deployment (Gen 2 Marketplace)
### Requirements
- Official HPE ClearPass Marketplace managed image.
- **Generation 2 VM** (Azure Marketplace images use **Standard** security type — Trusted Launch is NOT enabled natively out-of-the-box).

### Click-by-Click Azure Portal Steps
1. Search **ClearPass Policy Manager** in **Azure Marketplace** -> click **Create**.
2. **Basics Tab:** Select Subscription, Resource Group, VM Name, and Region.
3. **Security Type:** Select **Standard** (Trusted Launch/Secure Boot parameters are adjusted post-deployment only if supported/needed on Gen 2).
4. **Size Tab:** Select compatible VM size matching your profile (e.g., `Standard_D2s_v3` for C1000 equivalent, `Standard_D4s_v3` or higher for larger profiles — verify exact current sizing table in official Installation Guide).
5. **Administrator Account:** Select **SSH public key** authentication and download/save the `.pem` key pair.
6. **Networking Tab:** Configure VNet, Subnet, and **NSG (Network Security Group)** rules permitting RADIUS (`1812`/`1813`), CoA (`3799`), HTTPS (`443`), TACACS+ (`49`), SSH (`22`), LDAPS (`636`), NTP (`123`).
7. Click **Review + create** -> deploy -> connect via SSH to finish bootstrapping.

---

## 6. Post-Deployment Common Steps (All Platforms)
1. Accept the **EULA** in the VM/SSH console.
2. Configure primary interface: IP Address, Netmask, Default Gateway, DNS (forward + reverse PTR), and **NTP** (`UDP 123` — strictly required for clustering & AD/tokens).
3. Set **`appadmin`** CLI administrator password.
4. Once web services start, open `https://<IP_OR_FQDN>` (TCP `443`), apply licenses, and complete Policy Manager setup.
