from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
)
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class Vehicle(Base):
    __tablename__ = "vehicles"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True)
    nation = Column(String(50))
    rank = Column(String(10))
    vehicle_type = Column(String(50))
    br_arb = Column(Float, default=0)
    url = Column(String(500))


class Match(Base):
    __tablename__ = "matches"
    id = Column(Integer, primary_key=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"))
    date = Column(DateTime, default=datetime.utcnow)
    kills = Column(Integer, default=0)
    deaths = Column(Integer, default=0)
    won = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)
    vehicle = relationship("Vehicle")
