"""Battle-rating matchmaking maths.

Air Realistic Battles matches players within a +/-1.0 BR bracket: a 4.7
aircraft meets everything from 3.7 up to 5.7. This module is the single
source of truth for that calculation.

Deliberately plain functions rather than route handlers -- the API layer
calls these, and Phase 2's tool-calling assistant will call the same
functions rather than reimplementing the query.
"""

from sqlalchemy.orm import Session

from ..models import Plane

#: How far up and down the BR ladder matchmaking reaches.
BR_SPREAD = 1.0

#: Lowest battle rating in the game. Brackets are clamped here so a 1.0
#: aircraft never produces a nonsensical 0.0 lower bound.
MIN_BR = 1.0


def br_bracket(battle_rating: float) -> tuple[float, float]:
    """Return the (min, max) battle ratings this aircraft can be matched against.

    Both bounds are rounded to one decimal place, and that rounding is
    load-bearing rather than cosmetic. Battle ratings are not exactly
    representable in binary floating point, so ``2.7 - 1.0`` evaluates to
    ``1.7000000000000002`` -- fractionally *above* 1.7. Comparing stored
    ratings against that raw value silently drops every aircraft sitting
    exactly on the boundary. The same is true at 1.3 and 8.3, all real
    in-game ratings. Rounding pulls the bound back onto the value the
    player actually sees.
    """
    lower = max(MIN_BR, round(battle_rating - BR_SPREAD, 1))
    upper = round(battle_rating + BR_SPREAD, 1)
    return lower, upper


def planes_in_bracket(
    db: Session,
    br_min: float,
    br_max: float,
    exclude_id: int | None = None,
) -> list[Plane]:
    """Every aircraft whose battle rating falls inside an inclusive bracket.

    Opponents are intentionally *not* filtered by nation. Air RB teams are
    mixed, so you can and do meet your own nation's aircraft on the other
    side. Grouping the response by nation is a readability choice, not an
    exclusion rule.
    """
    query = db.query(Plane).filter(
        Plane.battle_rating >= br_min,
        Plane.battle_rating <= br_max,
    )
    if exclude_id is not None:
        query = query.filter(Plane.id != exclude_id)
    return query.order_by(Plane.nation, Plane.battle_rating, Plane.name).all()


def find_matchups(db: Session, plane: Plane) -> list[Plane]:
    """Every aircraft `plane` can face, excluding the aircraft itself."""
    br_min, br_max = br_bracket(plane.battle_rating)
    # Excluded by id, never by name -- two aircraft can share a display name
    # across nations, and only the id is guaranteed unique.
    return planes_in_bracket(db, br_min, br_max, exclude_id=plane.id)


def group_by_nation(planes: list[Plane]) -> dict[str, list[Plane]]:
    """Bucket aircraft by nation, preserving the incoming sort order."""
    grouped: dict[str, list[Plane]] = {}
    for plane in planes:
        grouped.setdefault(plane.nation, []).append(plane)
    return grouped
