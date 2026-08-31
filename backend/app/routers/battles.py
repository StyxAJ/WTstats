from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import BattleLog, Plane
from ..schemas import BattleLogCreate, BattleLogOut, BattleLogUpdate

router = APIRouter(prefix="/battles", tags=["battles"])


def _get_log_or_404(db: Session, battle_id: int) -> BattleLog:
    log = db.get(BattleLog, battle_id)
    if log is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No battle log with id {battle_id}",
        )
    return log


def _assert_plane_exists(db: Session, plane_id: int) -> None:
    """Reject unknown aircraft up front.

    SQLite does not enforce foreign keys by default, so without this check a
    log would attach itself to a plane that does not exist and fail later,
    somewhere less obvious.
    """
    if db.get(Plane, plane_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No plane with id {plane_id}",
        )


@router.post("/", response_model=BattleLogOut, status_code=status.HTTP_201_CREATED)
def create_battle_log(payload: BattleLogCreate, db: Session = Depends(get_db)):
    _assert_plane_exists(db, payload.plane_id)
    data = payload.model_dump()
    if data.get("date") is None:
        data["date"] = datetime.now(timezone.utc)
    log = BattleLog(**data)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


@router.get("/", response_model=list[BattleLogOut])
def list_battle_logs(
    db: Session = Depends(get_db),
    plane_id: int | None = Query(default=None, description="Filter to one aircraft"),
):
    query = db.query(BattleLog)
    if plane_id is not None:
        query = query.filter(BattleLog.plane_id == plane_id)
    return query.order_by(BattleLog.date.desc(), BattleLog.id.desc()).all()


@router.get("/{battle_id}", response_model=BattleLogOut)
def get_battle_log(battle_id: int, db: Session = Depends(get_db)):
    return _get_log_or_404(db, battle_id)


@router.put("/{battle_id}", response_model=BattleLogOut)
def update_battle_log(
    battle_id: int, payload: BattleLogUpdate, db: Session = Depends(get_db)
):
    """Partial update -- fields omitted from the body are left unchanged."""
    log = _get_log_or_404(db, battle_id)
    updates = payload.model_dump(exclude_unset=True)
    if "plane_id" in updates:
        _assert_plane_exists(db, updates["plane_id"])
    for field, value in updates.items():
        setattr(log, field, value)
    db.commit()
    db.refresh(log)
    return log


@router.delete("/{battle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_battle_log(battle_id: int, db: Session = Depends(get_db)):
    log = _get_log_or_404(db, battle_id)
    db.delete(log)
    db.commit()
