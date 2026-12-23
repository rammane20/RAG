"""Seed the Hybrid RAG assistant with rich FantaCo PDF, DOCX, and TXT documents.

Usage (against running FastAPI backend):
    python scripts/seed_demo_data.py --api http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent

SEED_FILES: list[Path] = [
    # HR
    REPO_ROOT / "notebooks" / "hr" / "FantaCo-Employee-Onboarding-Guide.pdf",
    # IT
    REPO_ROOT / "notebooks" / "it" / "FantaCo-IT-Handbook.pdf",
    # Sales
    REPO_ROOT / "notebooks" / "sales" / "FantaCo-Sales-FAQ.pdf",
    REPO_ROOT / "notebooks" / "sales" / "FantaCo-Sales-Operations-Manual.pdf",
    # Procurement
    REPO_ROOT / "notebooks" / "procurement" / "FantaCo-Procurement.pdf",
    # Legal
    REPO_ROOT / "notebooks" / "legal" / "FantaCo-Enterprise-Contract-Reviewer-Analyst-Policy-Procedure-Manual.pdf",
    # Tech Support (PDF + DOCX variety)
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-CloudSync-Installation-and-Initial-Setup-Mac.docx",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-CloudSync-Installation-and-Initial-Setup-Windows-PC.pdf",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-CloudSync-Installation-and-Initial-Setup-Android.pdf",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-CloudSync-Installation-and-Initial-Setup-iOS.pdf",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-CloudSync-Failing-to-Sync-Large-Camtasia-Files.pdf",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-CloudSync-Syncing-Between-Windows-PC-and-mobile-devices.pdf",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-TechGear-Pro-Laptop–Linux-Installation-Troubleshooting-Replacing-Windows.pdf",
    REPO_ROOT / "notebooks" / "techsupport" / "FantaCo-TechGear-Pro-Laptop–Supported-Video-Drivers-Downloads.pdf",
    # TXT Quick Reference & Glossary
    PROJECT_ROOT / "data_seed" / "FantaCo-Quick-Reference.txt",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload curated FantaCo documents to FastAPI.")
    parser.add_argument("--api", default="http://127.0.0.1:8000", help="FastAPI base URL")
    args = parser.parse_args()
    base = args.api.rstrip("/")

    indexed = 0
    skipped = 0
    failed = 0

    for path in SEED_FILES:
        if not path.exists():
            print(f"[MISSING] {path}")
            failed += 1
            continue

        with path.open("rb") as fh:
            resp = requests.post(
                f"{base}/upload",
                files={"file": (path.name, fh, "application/octet-stream")},
                timeout=120,
            )

        if resp.status_code in (200, 201):
            body = resp.json()
            status = body.get("status", "ok")
            print(f"[{status.upper():17}] {path.name} -> {body.get('message', '')}")
            if status == "duplicate_skipped":
                skipped += 1
            else:
                indexed += 1
        else:
            print(f"[HTTP {resp.status_code:3}] {path.name} -> {resp.text[:160]}")
            failed += 1

    health = requests.get(f"{base}/health", timeout=15).json()
    print(
        f"\nSeed complete: indexed/replaced={indexed}, skipped={skipped}, failed={failed} | "
        f"Total in store: {health['total_documents']} doc(s), {health['total_chunks']} chunk(s), "
        f"in_sync={health['chroma_bm25_in_sync']}"
    )


if __name__ == "__main__":
    main()
