"""
Idempotent demo seed script for DataIntell.

Run from the repo root:
    cd backend && python ../scripts/seed_demo_data.py

Creates synthetic sample files, person profiles, and keyword watchlist
entries so the demo UI has data to show immediately. Safe to run multiple
times — all inserts are guarded against duplicates.

All data is 100% synthetic. Not linked to real individuals.
"""
import sys
from pathlib import Path

# Resolve backend package on the path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.config import settings
from app.database import SessionLocal
from app.models.person import Person
from app.models.watchlist import Watchlist as WatchlistEntry
from app.models.enums import WatchType
from app.services.ingestion import ingest_upload

DEMO_LABEL = "[DEMO]"

# ---------------------------------------------------------------------------
# Synthetic text documents (public-domain / fictional content)
# ---------------------------------------------------------------------------

_DEMO_DOCS: list[tuple[str, str]] = [
    (
        "demo_briefing_alpha.txt",
        """\
INTELLIGENCE BRIEFING — ALPHA SECTOR [SYNTHETIC DEMO DATA]
Date: 2026-07-01

Subject: Anomalous activity near Port Zone 7

Analysis:
Regional sources report increased movement around Port Zone 7 during overnight
hours. Three individuals — designated Alpha-1, Alpha-2, and Alpha-3 — were
observed meeting at the waterfront on three separate occasions in June.

Alpha-1 is believed to hold logistics contacts in the broader region.
Alpha-2 has not been previously observed; affiliation unknown.
Alpha-3 is known to Alpha-1 and has prior contact with supply networks.

Keyword triggers matched: "meeting", "logistics", "overnight"

Recommended action: Continue passive monitoring. No immediate escalation.

NOTE: This document is entirely synthetic demo data generated for the
DataIntell sales demonstration. It does not represent real individuals,
events, or intelligence operations.
""",
    ),
    (
        "demo_report_harbor.txt",
        """\
FIELD REPORT — HARBOR DISTRICT [SYNTHETIC DEMO DATA]
Date: 2026-06-28

Observer: Agent Callsign: DELTA

Activity Log:
06:15 — Vehicle (dark sedan, unregistered) arrived at Warehouse 4.
06:30 — Three persons disembarked and entered the warehouse.
07:45 — Persons departed; vehicle headed north on Route 9.

Language detected: English (primary), Mandarin (secondary, brief exchange)

No packages were observed being transferred. Purpose of visit unclear.

Entities identified:
- Person: "Chen Wei" (possible alias) — male, 40-50 yrs
- Organization: "Pacific Meridian Trading" — shell company, no verifiable address
- Location: Warehouse 4, Harbor District, Port Zone 7

NOTE: This document is entirely synthetic demo data.
""",
    ),
    (
        "demo_transcript_audio_01.txt",
        """\
AUDIO TRANSCRIPT — INTERCEPT REF: AU-2026-0042 [SYNTHETIC DEMO DATA]

[00:00] Speaker A: We need to move the shipment before Thursday.
[00:08] Speaker B: Understood. Is the contact at the port confirmed?
[00:14] Speaker A: Yes. Chen will handle the logistics on our end.
[00:22] Speaker B: What about the secondary route through Zone 3?
[00:30] Speaker A: Backup only. Primary is still the harbor.
[00:38] Speaker B: Acknowledged. I'll have the team ready by Wednesday night.
[00:45] Speaker A: Good. No communications after midnight — radio silence.

Language: English
Detected keywords: "shipment", "logistics", "harbor", "team"

NOTE: This transcript is entirely synthetic demo data.
""",
    ),
    (
        "demo_org_profile.txt",
        """\
ORGANIZATION PROFILE [SYNTHETIC DEMO DATA]

Name: Pacific Meridian Trading Ltd.
Type: Shell company / front organization (suspected)
Region: Southeast Asia (unverified)

Known associates:
- Alpha-1: primary contact, logistics coordinator
- Chen Wei: operational liaison (alias suspected)

Activity pattern:
- Quarterly shipments through Port Zone 7
- Overnight activity spikes in months 3, 6, 9, 12
- Frequent contact with harbor district entities

Risk assessment: MEDIUM — under passive monitoring

Entities: Pacific Meridian Trading, Alpha-1, Chen Wei, Port Zone 7,
harbor, logistics, shipment, overnight

NOTE: Entirely synthetic demo data. Not based on any real organization.
""",
    ),
]

# ---------------------------------------------------------------------------
# Persons to profile
# ---------------------------------------------------------------------------

_DEMO_PERSONS: list[dict] = [
    {"full_name": "Alpha-1 (Demo)", "affiliation": "Pacific Meridian Trading [DEMO]"},
    {"full_name": "Alpha-2 (Demo)", "affiliation": "Unknown [DEMO]"},
    {"full_name": "Chen Wei (Demo)", "affiliation": "Harbor District Operative [DEMO]"},
]

# ---------------------------------------------------------------------------
# Keyword watchlist entries
# ---------------------------------------------------------------------------

_DEMO_KEYWORDS: list[dict] = [
    {"label": "Shipment alert [DEMO]", "keyword": "shipment"},
    {"label": "Logistics keyword [DEMO]", "keyword": "logistics"},
    {"label": "Overnight activity [DEMO]", "keyword": "overnight"},
    {"label": "Harbor zone [DEMO]", "keyword": "harbor"},
]


def _seed_files(db) -> int:
    from app.models.uploaded_file import UploadedFile

    created = 0
    for filename, content in _DEMO_DOCS:
        exists = db.query(UploadedFile).filter(UploadedFile.filename == filename).first()
        if exists:
            print(f"  skip (exists): {filename}")
            continue
        uploaded = ingest_upload(db, filename, content.encode("utf-8"))
        print(f"  created file id={uploaded.id}: {filename}")
        created += 1
    return created


def _seed_persons(db) -> int:
    created = 0
    for p in _DEMO_PERSONS:
        exists = db.query(Person).filter(Person.full_name == p["full_name"]).first()
        if exists:
            print(f"  skip (exists): {p['full_name']}")
            continue
        person = Person(full_name=p["full_name"], affiliation=p.get("affiliation"))
        db.add(person)
        db.commit()
        print(f"  created person id={person.id}: {person.full_name}")
        created += 1
    return created


def _seed_watchlist(db) -> int:
    created = 0
    for entry in _DEMO_KEYWORDS:
        exists = (
            db.query(WatchlistEntry)
            .filter(
                WatchlistEntry.watch_type == WatchType.KEYWORD,
                WatchlistEntry.keyword == entry["keyword"],
            )
            .first()
        )
        if exists:
            print(f"  skip (exists): keyword '{entry['keyword']}'")
            continue
        w = WatchlistEntry(
            watch_type=WatchType.KEYWORD,
            label=entry["label"],
            keyword=entry["keyword"],
            is_active=True,
        )
        db.add(w)
        db.commit()
        print(f"  created watchlist id={w.id}: {entry['keyword']}")
        created += 1
    return created


def main():
    print("DataIntell — seeding demo data")
    print("All content is 100% synthetic; not linked to real individuals.\n")

    db = SessionLocal()
    try:
        print("[1/3] Sample documents")
        n_files = _seed_files(db)

        print(f"\n[2/3] Person profiles")
        n_persons = _seed_persons(db)

        print(f"\n[3/3] Keyword watchlist")
        n_kw = _seed_watchlist(db)

        print(f"\nDone — created {n_files} file(s), {n_persons} person(s), {n_kw} watchlist entry/ies.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
