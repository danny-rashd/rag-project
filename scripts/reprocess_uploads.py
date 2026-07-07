"""
Reprocess uploaded files that never had the pipeline run.

Run from backend/:
    python ../scripts/reprocess_uploads.py

Processes all files with status UPLOADED or FAILED.
Pass --file-id N to reprocess a single file regardless of status.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

import argparse
from app.database import SessionLocal
from app.models.enums import FileStatus
from app.models.uploaded_file import UploadedFile
from app.workers.pipeline import process_uploaded_file


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file-id", type=int, help="Reprocess a specific file ID")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.file_id:
            files = db.query(UploadedFile).filter(UploadedFile.id == args.file_id).all()
        else:
            files = (
                db.query(UploadedFile)
                .filter(UploadedFile.status.in_([FileStatus.UPLOADED, FileStatus.FAILED]))
                .all()
            )
    finally:
        db.close()

    if not files:
        print("No files to reprocess.")
        return

    print(f"Reprocessing {len(files)} file(s)...\n")
    for f in files:
        print(f"[{f.id}] {f.filename} ({f.modality}, was: {f.status})")
        process_uploaded_file(f.id)
        db2 = SessionLocal()
        updated = db2.query(UploadedFile).filter(UploadedFile.id == f.id).first()
        print(f"      → {updated.status}\n")
        db2.close()


if __name__ == "__main__":
    main()
