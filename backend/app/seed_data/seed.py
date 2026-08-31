"""Rebuild the plane table from planes.json.

    python -m backend.app.seed_data.seed           # add new, update existing
    python -m backend.app.seed_data.seed --reset   # wipe everything first

Aircraft are matched by name, so the default mode is safe to re-run: it
updates stats that have changed, inserts anything new, and leaves logged
battles alone. --reset drops every table, which destroys the battle log too.

The stats and battle ratings in planes.json are hand-curated approximations
of in-game values, captured at one point in time. Gaijin rebalances BRs most
patches -- treat this as a reference set for the matchup maths, not as an
authoritative stat card.
"""

import argparse
import json
from pathlib import Path

from ..database import Base, SessionLocal, engine
from ..models import Plane

DATA_FILE = Path(__file__).parent / "planes.json"

FIELDS = (
    "nation",
    "battle_rating",
    "rank",
    "plane_type",
    "top_speed_kph",
    "climb_rate_ms",
    "turn_time_s",
    "armament",
)


def load_planes() -> list[dict]:
    with DATA_FILE.open(encoding="utf-8") as fh:
        return json.load(fh)


def seed(reset: bool = False) -> tuple[int, int]:
    """Load the seed file into the database. Returns (created, updated)."""
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    records = load_planes()
    created = updated = 0

    db = SessionLocal()
    try:
        existing = {plane.name: plane for plane in db.query(Plane).all()}
        for record in records:
            plane = existing.get(record["name"])
            if plane is None:
                db.add(Plane(**record))
                created += 1
            else:
                for field in FIELDS:
                    setattr(plane, field, record[field])
                updated += 1
        db.commit()
    finally:
        db.close()

    return created, updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reset",
        action="store_true",
        help="drop all tables first (this also deletes every logged battle)",
    )
    args = parser.parse_args()

    created, updated = seed(reset=args.reset)
    print(f"Seeding complete: {created} created, {updated} updated.")


if __name__ == "__main__":
    main()
