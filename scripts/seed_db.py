"""CLI script to initialize the database and seed the Twiggy Genie v1 dataset."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db
from app.services.importer import import_dataset


def main() -> None:
    force = "--force" in sys.argv
    init_db()
    with SessionLocal() as db:
        report = import_dataset(db, force_refresh=force)
    print(f"Source directory:     {report.source_dir}")
    print(f"Skipped existing:     {report.skipped_existing}")
    print(f"Restaurants imported: {report.restaurants_imported}")
    print(f"Dishes imported:      {report.dishes_imported}")
    print(f"Closed restaurants:   {report.closed_restaurants}")
    print(f"Injections flagged:   {report.injections_flagged}")
    print(f"Invalid rows:         {len(report.invalid_rows)}")
    for row in report.invalid_rows[:20]:
        print("  INVALID:", row)


if __name__ == "__main__":
    main()
