from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


class Plane(Base):
    """A single aircraft. `battle_rating` drives all matchmaking logic."""

    __tablename__ = "planes"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    nation = Column(String(50), nullable=False, index=True)
    battle_rating = Column(Float, nullable=False, index=True)
    # Shown as Roman numerals in game (I-VIII); stored as an int so it sorts.
    rank = Column(Integer, nullable=False)
    # Airframe class: fighter / bomber / attacker / interceptor.
    plane_type = Column(String(50), nullable=False, index=True)
    top_speed_kph = Column(Integer, nullable=False)
    climb_rate_ms = Column(Float, nullable=False)
    turn_time_s = Column(Float, nullable=False)
    # JSON rather than a delimited string: portable to Postgres and needs no
    # parsing helper on the way out.
    armament = Column(JSON, nullable=False, default=list)

    battle_logs = relationship(
        "BattleLog", back_populates="plane", cascade="all, delete-orphan"
    )


class BattleLog(Base):
    """One recorded sortie in this aircraft.

    Named BattleLog, not Match, so it is never confused with a *matchup* --
    a battle you flew is the opposite concept to an opponent you might face.
    """

    __tablename__ = "battle_logs"

    id = Column(Integer, primary_key=True)
    plane_id = Column(Integer, ForeignKey("planes.id"), nullable=False, index=True)
    date = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    kills = Column(Integer, default=0, nullable=False)
    deaths = Column(Integer, default=0, nullable=False)
    won = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)

    plane = relationship("Plane", back_populates="battle_logs")
