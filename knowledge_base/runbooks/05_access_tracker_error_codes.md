---
title: "ClearPass Access Tracker & System Error Codes Reference (200 & 500 Series)"
version: all
module: troubleshooting
hypervisor: all
source_type: runbook
source_url: "https://arubanetworking.hpe.com/techdocs/"
---

# ClearPass Access Tracker & System Error Codes Reference

Inspect error codes under **`Monitoring > Live Monitoring > Access Tracker`** (Summary / Alerts / Output tabs).

## Error 205: Authentication Source not configured for service
- **Meaning:** Request matched a Service, but the Authentication Source holding user/device credentials (Active Directory, LDAP, Local User Repository) is not added to that Service.
- **Fix:**
  1. Go to **`Configuration > Services`** and open the matched Service.
  2. Click the **`Authentication`** tab.
  3. Add the required Authentication Source(s) and save.

## Error 215: TLS session error
- **Meaning:** TLS handshake failure during EAP-TLS, PEAP, or EAP-TTLS. Most common cause: client endpoint does not trust the ClearPass RADIUS server certificate CA chain, or a RADIUS proxy/load balancer is fragmenting/corrupting TLS packets.
- **Fix:**
  1. Ensure Root and Intermediate CA certificates for the ClearPass server certificate are installed and trusted on the endpoint.
  2. Verify the right certificate is bound under **`Administration > Certificates > Service Certificates`**.
  3. Check load balancer / RADIUS proxy MTU and fragmentation behavior.

## Error 216: User authentication failed
- **Meaning:** Backend credential validation failed (wrong password, locked account, or datatype mismatch against SQL auth sources).
- **Fix:**
  1. Confirm user credentials and check account lockout status in AD / Event Viewer.
  2. For external SQL databases (e.g., MS-SQL), ensure password fields return as string (`VARCHAR`), not integer.

## Error 226: User account expired or not active yet
- **Meaning:** Account validity timeframe has passed or its activation date is in the future.
- **Fix:** Update activation/expiration dates in AD, Guest Repository, or Local User Repository.

## Error 227: User account needs approval
- **Meaning:** ClearPass Guest / Onboard account requires sponsor or administrator approval before access is allowed.
- **Fix:** Approve the account in the Guest portal / sponsor email workflow and verify enforcement pre-approval rules.

## Error 230: User account has exceeded session count limit
- **Meaning:** Concurrent active session limit exceeded for that user/device.
- **Fix:** Clear stale sessions in Endpoint Repository / Active Sessions or adjust session count limits in enforcement/repository rules.

## Error 231: Account parameter or limit exceeded
- **Meaning:** A cumulative restriction threshold (e.g., session time limit, bandwidth cap, or policy counter) has been tripped.
- **Fix:** Review user/endpoint repository attributes and reset or expand the tripped restriction.

## Error 500: Internal Server Error
- **Meaning:** ClearPass Policy Manager or an internal extension/service encountered an unexpected failure.
- **Fix:**
  1. If tied to an Extension, check **`Administration > Extensions`** / Server Configuration and restart the extension service.
  2. Check **`Monitoring > Event Viewer`** for disk utilization, database, or daemon crash alerts.
  3. Collect logs / contact HPE Aruba TAC if persistent after reboot.

## Error 502: Bad Gateway
- **Meaning:** ClearPass acting as reverse proxy or calling an internal microservice / external Context Server / MDM API got an invalid or empty upstream response.
- **Fix:**
  1. Check reachability to external API server / firewall / MDM integration.
  2. Via CLI (`appadmin`), run `service status all` to identify stopped ClearPass processes.
  3. Restart the affected service or check cluster publisher/subscriber sync.
