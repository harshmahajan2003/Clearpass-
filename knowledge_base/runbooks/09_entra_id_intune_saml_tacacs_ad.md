---
title: "ClearPass Entra ID (SAML), Intune Extension, AD/MSCHAPv2, Certificates & TACACS+"
version: all
module: ad_ldaps
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Identity, Cloud, Certificates & TACACS+ Playbook

## 1. Active Directory Domain Join, MSCHAPv2 & LDAPS
1. **NTP First:** Kerberos breaks if clock skew > 5 minutes (keep **< 30 seconds**). Run `show ntp`.
2. **Domain Join Check:** **`Administration > Server Manager > Server Configuration`**. If broken, re-join with Domain Admin (watch for special characters in password if join fails).
3. **LDAPS / Global Catalog:** Permit **TCP 636** (LDAPS) and **TCP 3269** (Global Catalog SSL). Import AD Root + Intermediate CA into **`Administration > Certificates > Trust Store`** (check *LDAPS* and *RADIUS Trust*).
4. **MSCHAPv2 Errors:** Check **Access Tracker** inner method alerts for account lockout, expired password, or wrong Base DN search path.

---

## 2. Microsoft Entra ID (Azure AD) SAML SSO
### Setup & Troubleshooting
- **Exact URL Match (case-sensitive):** Ensure **Identifier (Entity ID)** and **Reply URL (ACS URL)** match between Entra Enterprise App and ClearPass SSO:
  `https://<cp-fqdn>/networkservices/saml2/sp/acs`
- **Signature Verification Failed:** Download latest Federation Metadata XML from Entra ID and trust Entra's signing certificate under **`Configuration > Trust List > Certificate Trust`** (or Administration Trust Store per version).

> **CRITICAL LIMITATION — TACACS+ CANNOT USE SAML:**
> ClearPass Web GUI Admin login works with SAML, **but TACACS+ (SSH/Console to switches) CANNOT process SAML tokens** because TACACS+ uses interactive PAP/CHAP/ASCII prompts.
> **Solution:** Create a dedicated **TACACS+ Enforcement Service** pointing to an LDAP source synced with Entra ID (e.g., **Microsoft Entra Domain Services / Secure LDAP**) or OAuth-based token validators, then map groups to shell privilege levels (`Privilege Level 15` / `admin`).

---

## 3. Microsoft Intune Extension (Graph API Compliance)
- **Required Azure App Registration API Permissions (Application + Admin Consent):**
  - `DeviceManagementManagedDevices.Read.All`
  - `Group.Read.All`
- **Empty Attributes / Latency:**
  - Verify Admin Consent is green in Azure Portal.
  - Tune Intune Extension caching knobs if real-time Graph calls add latency (e.g., `"httpCacheTtlInSeconds": 30`, `"httpCacheMaxEntries": 100`).

---

## 4. Certificates Checklist (HTTPS, RADIUS, RadSec)
- **Extended Key Usage (EKU):** Server certificates bound to ClearPass Policy Service require **Server Authentication** (and **Client Authentication** if mutual TLS / RadSec client).
- **SAN / CN Match:** Must match exact FQDN validated by endpoints / Mist RadSec SNI.
- **Revocation (CRL / OCSP):** Ensure firewalls permit outbound/internal HTTP/HTTPS to CRL Distribution Points / OCSP responders when revocation checking is enabled.
- **ClearPass 6.14 Note:** Verify EAP-TLS client OS compatibility with **TLSv1.3** and PQC readiness notes in 6.14 Release Notes.
