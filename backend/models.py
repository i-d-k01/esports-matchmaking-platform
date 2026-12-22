"""
models.py
---------
SQLAlchemy ORM models mapped to the MySQL schema created by
database/init.sql. These mirror the tables exactly; the Elo
recalculation itself is handled by the MySQL trigger, not here.
"""

from sqlalchemy import (
    Column, Integer, String, DECIMAL, Enum, ForeignKey, TIMESTAMP, func
)
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    elo_rating = Column(Integer, nullable=False, default=1200)
    created_at = Column(TIMESTAMP, server_default=func.now())


class Tournament(Base):
    __tablename__ = "tournaments"

    tournament_id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False)
    format = Column(Enum("single_elimination", "double_elimination"), default="single_elimination")
    status = Column(Enum("pending", "ongoing", "completed"), default="pending")
    created_at = Column(TIMESTAMP, server_default=func.now())

    matches = relationship("Match", back_populates="tournament")


class Match(Base):
    __tablename__ = "matches"

    match_id = Column(Integer, primary_key=True, index=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.tournament_id"))
    round_number = Column(Integer, nullable=False)
    bracket_type = Column(Enum("winners", "losers", "grand_final"), default="winners")
    player1_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    player2_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    winner_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    status = Column(Enum("scheduled", "in_progress", "completed"), default="scheduled")
    scheduled_at = Column(TIMESTAMP, nullable=True)
    completed_at = Column(TIMESTAMP, nullable=True)

    tournament = relationship("Tournament", back_populates="matches")


class MatchmakingQueue(Base):
    __tablename__ = "matchmaking_queue"

    queue_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    status = Column(Enum("waiting", "matched", "cancelled"), default="waiting", nullable=False)
    joined_at = Column(TIMESTAMP, server_default=func.now())

    user = relationship("User")


class Superchat(Base):
    __tablename__ = "superchats"
    superchat_id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.match_id"), nullable=True)
    sender_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    amount = Column(DECIMAL(10, 2), nullable=False)
    message = Column(String(280), nullable=True)
    payment_status = Column(Enum("pending", "completed", "failed"), default="pending")
    transaction_reference = Column(String(100), unique=True, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())
