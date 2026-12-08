"""
Initialize and seed the Bennett University SOST College ERP database.

Usage:
    python scripts/seed_sost_db.py           # Migrate and seed if DB is empty
    python scripts/seed_sost_db.py --reset   # Backup existing DB, recreate schema, and seed fresh
"""

import argparse
import datetime
import os
import shutil
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
DB_PATH = os.path.join(BACKEND_DIR, "erp_portal.db")

sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate and seed the SOST College ERP SQLite database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Back up any existing erp_portal.db and re-seed a clean database from scratch.",
    )
    args = parser.parse_args()

    if args.reset and os.path.exists(DB_PATH):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{DB_PATH}.bak_{ts}"
        shutil.copy2(DB_PATH, backup_path)
        print(f"[Backup] Saved previous database to {backup_path}")
        for suffix in ("", "-wal", "-shm"):
            p = f"{DB_PATH}{suffix}"
            if os.path.exists(p):
                os.remove(p)

    t0 = time.time()
    from app.migrate import prepare_database
    from app.seed import seed_database
    from app.seed_academic import seed_academic_structure

    prepare_database()
    seed_database()
    seed_academic_structure()
    print(f"[Done] Database migration and SOST seeding completed in {time.time() - t0:.2f}s.")


if __name__ == "__main__":
    main()
