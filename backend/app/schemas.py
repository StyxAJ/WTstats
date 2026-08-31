from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Closed sets: the game has a fixed roster of nations and airframe classes, so
# these are validated rather than accepted as free text. A typo like "usa" or
# "Fighter" is rejected at the edge instead of silently producing an aircraft
# that no filter will ever match.
Nation = Literal[
    "USA",
    "Germany",
    "USSR",
    "Britain",
    "Japan",
    "Italy",
    "France",
    "Sweden",
    "Israel",
    "China",
]
PlaneType = Literal["fighter", "bomber", "attacker", "interceptor"]


# --------------------------------------------------------------------------
# Plane
# --------------------------------------------------------------------------
class PlaneBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    nation: Nation
    battle_rating: float = Field(ge=1.0, le=14.0)
    rank: int = Field(ge=1, le=8)
    plane_type: PlaneType
    top_speed_kph: int = Field(gt=0)
    climb_rate_ms: float = Field(gt=0)
    turn_time_s: float = Field(gt=0)
    armament: list[str] = Field(default_factory=list)


class PlaneCreate(PlaneBase):
    pass


class PlaneUpdate(BaseModel):
    """Every field optional -- unset fields are left untouched."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    nation: Nation | None = None
    battle_rating: float | None = Field(default=None, ge=1.0, le=14.0)
    rank: int | None = Field(default=None, ge=1, le=8)
    plane_type: PlaneType | None = None
    top_speed_kph: int | None = Field(default=None, gt=0)
    climb_rate_ms: float | None = Field(default=None, gt=0)
    turn_time_s: float | None = Field(default=None, gt=0)
    armament: list[str] | None = None


class PlaneOut(PlaneBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


# --------------------------------------------------------------------------
# Matchups -- the differentiator
# --------------------------------------------------------------------------
class MatchupResponse(BaseModel):
    """Who this aircraft can meet in an Air RB lobby.

    Full stats are inlined for every opponent so a side-by-side comparison
    needs no follow-up request.
    """

    plane: PlaneOut
    br_min: float
    br_max: float
    total_matchups: int
    by_nation: dict[str, list[PlaneOut]]


# --------------------------------------------------------------------------
# Battle log
# --------------------------------------------------------------------------
class BattleLogBase(BaseModel):
    kills: int = Field(default=0, ge=0)
    deaths: int = Field(default=0, ge=0)
    won: bool = False
    notes: str | None = None
    date: datetime | None = None


class BattleLogCreate(BattleLogBase):
    plane_id: int


class BattleLogUpdate(BaseModel):
    kills: int | None = Field(default=None, ge=0)
    deaths: int | None = Field(default=None, ge=0)
    won: bool | None = None
    notes: str | None = None
    date: datetime | None = None
    plane_id: int | None = None


class BattleLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plane_id: int
    date: datetime
    kills: int
    deaths: int
    won: bool
    notes: str | None = None


class PlaneStats(BaseModel):
    """Aggregate performance across every logged sortie in one aircraft."""

    plane_id: int
    plane_name: str
    battles: int
    wins: int
    losses: int
    win_rate: float = Field(description="Percentage, 0-100. 0.0 when no battles.")
    kills: int
    deaths: int
    kd_ratio: float = Field(
        description="Kills per death. With zero deaths this is the kill count."
    )
    avg_kills: float
