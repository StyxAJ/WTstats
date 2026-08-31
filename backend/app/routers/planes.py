from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import BattleLog, Plane
from ..schemas import (
    MatchupResponse,
    PlaneCreate,
    PlaneOut,
    PlaneStats,
    PlaneUpdate,
    Nation,
    PlaneType,
)
from ..services.matchups import br_bracket, find_matchups, group_by_nation

router = APIRouter(prefix="/planes", tags=["planes"])


def _get_plane_or_404(db: Session, plane_id: int) -> Plane:
    plane = db.get(Plane, plane_id)
    if plane is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No plane with id {plane_id}",
        )
    return plane


@router.post("/", response_model=PlaneOut, status_code=status.HTTP_201_CREATED)
def create_plane(payload: PlaneCreate, db: Session = Depends(get_db)):
    plane = Plane(**payload.model_dump())
    db.add(plane)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A plane named {payload.name!r} already exists",
        )
    db.refresh(plane)
    return plane


@router.get("/", response_model=list[PlaneOut])
def list_planes(
    db: Session = Depends(get_db),
    nation: Nation | None = Query(default=None),
    plane_type: PlaneType | None = Query(default=None),
    br_min: float | None = Query(default=None, ge=1.0, le=14.0),
    br_max: float | None = Query(default=None, ge=1.0, le=14.0),
    rank: int | None = Query(default=None, ge=1, le=8),
):
    """List aircraft. Every filter is optional and they combine freely."""
    query = db.query(Plane)
    if nation is not None:
        query = query.filter(Plane.nation == nation)
    if plane_type is not None:
        query = query.filter(Plane.plane_type == plane_type)
    if br_min is not None:
        query = query.filter(Plane.battle_rating >= br_min)
    if br_max is not None:
        query = query.filter(Plane.battle_rating <= br_max)
    if rank is not None:
        query = query.filter(Plane.rank == rank)
    return query.order_by(Plane.battle_rating, Plane.nation, Plane.name).all()


@router.get("/{plane_id}", response_model=PlaneOut)
def get_plane(plane_id: int, db: Session = Depends(get_db)):
    return _get_plane_or_404(db, plane_id)


@router.get("/{plane_id}/matchups", response_model=MatchupResponse)
def get_matchups(plane_id: int, db: Session = Depends(get_db)):
    """Which aircraft this plane can meet in an Air RB lobby.

    The +/-1.0 bracket is returned alongside the results so a client can
    render "facing 3.7 - 5.7" without recomputing the maths.
    """
    plane = _get_plane_or_404(db, plane_id)
    br_min, br_max = br_bracket(plane.battle_rating)
    opponents = find_matchups(db, plane)
    grouped = group_by_nation(opponents)
    return MatchupResponse(
        plane=PlaneOut.model_validate(plane),
        br_min=br_min,
        br_max=br_max,
        total_matchups=len(opponents),
        by_nation={
            nation: [PlaneOut.model_validate(p) for p in planes]
            for nation, planes in grouped.items()
        },
    )


@router.get("/{plane_id}/stats", response_model=PlaneStats)
def get_plane_stats(plane_id: int, db: Session = Depends(get_db)):
    """Aggregate performance across every logged sortie in this aircraft."""
    plane = _get_plane_or_404(db, plane_id)

    battles, kills, deaths, wins = (
        db.query(
            func.count(BattleLog.id),
            func.coalesce(func.sum(BattleLog.kills), 0),
            func.coalesce(func.sum(BattleLog.deaths), 0),
            func.coalesce(func.sum(case((BattleLog.won.is_(True), 1), else_=0)), 0),
        )
        .filter(BattleLog.plane_id == plane_id)
        .one()
    )

    return PlaneStats(
        plane_id=plane.id,
        plane_name=plane.name,
        battles=battles,
        wins=wins,
        losses=battles - wins,
        win_rate=round(wins / battles * 100, 1) if battles else 0.0,
        kills=kills,
        deaths=deaths,
        # With no deaths there is nothing to divide by; the kill count is the
        # conventional stand-in and keeps the field a plain number.
        kd_ratio=round(kills / deaths, 2) if deaths else float(kills),
        avg_kills=round(kills / battles, 2) if battles else 0.0,
    )


@router.put("/{plane_id}", response_model=PlaneOut)
def update_plane(plane_id: int, payload: PlaneUpdate, db: Session = Depends(get_db)):
    """Partial update -- fields omitted from the body are left unchanged."""
    plane = _get_plane_or_404(db, plane_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(plane, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another plane already uses that name",
        )
    db.refresh(plane)
    return plane


@router.delete("/{plane_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plane(plane_id: int, db: Session = Depends(get_db)):
    plane = _get_plane_or_404(db, plane_id)
    db.delete(plane)
    db.commit()
