"""End-to-end smoke test for chunking, ingestion, hybrid search, sanitizer, and field notes."""

from __future__ import annotations

import tempfile
from pathlib import Path

from src.engine import ask_copilot
from src.field_notes import save_field_note
from src.ingest import ingest_all
from src.sanitizer import sanitize_text
from src.store import HybridStore


def run() -> None:
    # 1. Test Sanitizer
    raw = (
        "NAD IP=10.20.30.40 public=203.0.113.15 MAC=AA:BB:CC:11:22:33 "
        "user=rahul@acme.local shared_secret=SuperSecret123! password=MyPass99"
    )
    san = sanitize_text(raw, extra_domains=("acme.local",))
    assert "10.20.30.40" not in san.sanitized_text, "Private IP leaked!"
    assert "203.0.113.15" not in san.sanitized_text, "Public IP leaked!"
    assert "AA:BB:CC:11:22:33" not in san.sanitized_text, "MAC leaked!"
    assert "SuperSecret123!" not in san.sanitized_text, "Shared secret leaked!"
    assert "MyPass99" not in san.sanitized_text, "Password leaked!"
    assert "acme.local" not in san.sanitized_text, "Domain leaked!"
    print("[PASS] Sanitizer:", san.counts)

    # 2. Test Ingestion + Hybrid Retrieval in isolated temp DB
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test.sqlite"
        store = HybridStore(db_path=db)
        res = ingest_all(rebuild=True, store=store, compute_dense=False)
        stats = store.stats()
        assert stats["total_docs"] >= 4, f"Expected >=4 docs, got {stats['total_docs']}"
        assert stats["total_chunks"] >= 8, f"Expected >=8 chunks, got {stats['total_chunks']}"
        print("[PASS] Ingestion:", res, stats["by_module"])

        # 3. Query VMware deployment
        r1 = ask_copilot(
            query="VMware ESXi par ClearPass OVA deploy appadmin steps",
            mode="deploy",
            version="all",
            hypervisor="vmware",
            store=store,
        )
        assert r1.sources, "Expected sources for VMware deployment query!"
        assert "01_vm_deployment_guide" in r1.sources[0].doc_path, f"Unexpected top doc: {r1.sources[0].doc_path}"
        print("[PASS] VMware Deploy top hit:", r1.sources[0].doc_path, f"score={r1.sources[0].score}")

        # 4. Query CoA-NAK error code
        r2 = ask_copilot(
            query="CoA-NAK port 3799 guest login",
            mode="troubleshoot",
            version="all",
            hypervisor="all",
            store=store,
        )
        assert r2.sources, "Expected sources for CoA-NAK query!"
        assert any("3799" in s.text for s in r2.sources[:3]), "Expected port 3799 in top 3 hits!"
        assert any("CoA-NAK" in s.error_codes for s in r2.sources[:2]), f"Expected CoA-NAK in error_codes: {[s.error_codes for s in r2.sources[:2]]}"
        print("[PASS] CoA-NAK top hit:", r2.sources[0].doc_path, f"error_codes={r2.sources[0].error_codes}")

        # 5. Query LDAPS port 636
        r3 = ask_copilot(
            query="LDAPS port 636 certificate trust AD failure",
            mode="troubleshoot",
            version="all",
            hypervisor="all",
            store=store,
        )
        assert r3.sources, "Expected sources for LDAPS query!"
        print("[PASS] LDAPS top hit:", r3.sources[0].doc_path, f"score={r3.sources[0].score}")

        # 6. Query exact Error 215 (TLS session error)
        r4 = ask_copilot(
            query="Access Tracker Error 215 TLS session error",
            mode="troubleshoot",
            version="all",
            hypervisor="all",
            store=store,
        )
        assert any("05_access_tracker_error_codes" in s.doc_path for s in r4.sources[:2]), "Expected error code doc for Error 215!"
        print("[PASS] Error 215 top hit:", r4.sources[0].doc_path, f"error_codes={r4.sources[0].error_codes}")

        # 7. Version-locked sizing query (6.12 C2000V)
        r5 = ask_copilot(
            query="C2000V vCPU RAM disk requirements",
            mode="deploy",
            version="6.12",
            hypervisor="vmware",
            store=store,
        )
        assert any("6.12" in s.doc_path for s in r5.sources[:2]), "Expected 6.12 doc for C2000V sizing!"
        assert any("16 GB" in s.text and "1,000 GB" in s.text for s in r5.sources[:2]), "Expected exact 6.12 C2000V sizing!"
        print("[PASS] 6.12 C2000V top hit:", r5.sources[0].doc_path, f"ver={r5.sources[0].version}")

        # 8. Version-locked 6.11 upgrade note (UEFI / fresh install)
        r6 = ask_copilot(
            query="upgrade from 6.10 to 6.11 UEFI",
            mode="deploy",
            version="6.11",
            hypervisor="all",
            store=store,
        )
        assert any("6.11" in s.doc_path for s in r6.sources[:2]), "Expected 6.11 upgrade note!"
        print("[PASS] 6.11 Upgrade top hit:", r6.sources[0].doc_path, f"ver={r6.sources[0].version}")

        # 9. Multi-platform checks (Hyper-V, KVM, Nutanix, AWS, Azure)
        for plat, term in [
            ("hyperv", "Hyper-V VHDX Generation 2 MAC spoofing"),
            ("kvm", "KVM qcow2 virt-install br0"),
            ("nutanix", "Nutanix AHV Prism Element clone from image"),
            ("aws", "AWS Marketplace EC2 AMI Elastic IP"),
            ("azure", "Azure Marketplace Gen 2 Standard_D2s_v3 NSG"),
            ("hardware", "C3010 R1V82A DL360 RAID-10 iLO"),
        ]:
            rp = ask_copilot(query=term, mode="deploy", version="all", hypervisor=plat, store=store)
            assert rp.sources, f"No hit for platform {plat}!"
            print(f"[PASS] Platform {plat} top hit:", rp.sources[0].doc_path)

        # 10. Clustering, Multi-vendor NAD, Guest/OnGuard/OnBoard, Entra ID/TACACS+
        for label, q, expected in [
            ("Cluster", "Standby Publisher VIP UCARP 5432 7432", "06_clustering_ha_vip_standby"),
            ("AOS-CX", "Aruba AOS-CX das client 3799", "07_multi_vendor_nad_integration"),
            ("Mist RadSec", "Juniper Mist RadSec TCP 2083 EX4400", "07_multi_vendor_nad_integration"),
            ("OnGuard", "OnGuard Agent Controller 25427 MAC caching SCEP", "08_guest_mac_caching_onguard_onboard_scep"),
            ("TACACS+ SAML", "TACACS+ Entra ID SAML Intune Graph API", "09_entra_id_intune_saml_tacacs_ad"),
        ]:
            rq = ask_copilot(query=q, mode="troubleshoot", version="all", hypervisor="all", store=store)
            assert any(expected in s.doc_path for s in rq.sources[:2]), f"{label} expected {expected}, got {[s.doc_path for s in rq.sources[:2]]}"
            print(f"[PASS] {label} top hit:", rq.sources[0].doc_path)

    # Verify field_notes function is importable and syntax-clean
    assert callable(save_field_note)
    print("[ALL PASS] Smoke tests succeeded.")


if __name__ == "__main__":
    run()
