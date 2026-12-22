# File: backend/schemas.py
from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    username: str
    email: str
    elo_rating: int
    created_at: datetime


class TournamentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tournament_id: int
    title: str
    format: str
    status: str


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    match_id: int
    tournament_id: int
    round_number: int
    bracket_type: str
    player1_id: Optional[int]
    player2_id: Optional[int]
    winner_id: Optional[int]
    status: str


class MatchCompleteRequest(BaseModel):
    winner_id: int


class MatchmakingJoinRequest(BaseModel):
    username: Optional[str] = Field(default=None, min_length=1, max_length=50)
    user_id: Optional[int] = None


class MatchmakingQueueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    queue_id: int
    user_id: int
    status: str
    joined_at: datetime


class MatchmakingQueueDetailOut(BaseModel):
    queue_id: int
    user_id: int
    username: str
    elo_rating: int
    status: str
    joined_at: datetime


class StatsOut(BaseModel):
    total_records: int
    total_users: int
    waiting_in_queue: int
    matched_in_queue: int
    completed_matches: int
    superchat_pool: float


class SuperchatCreate(BaseModel):
    match_id: Optional[int] = None
    sender_id: Optional[int] = None
    sender_name: Optional[str] = Field(default=None, max_length=50)
    amount: Decimal = Field(gt=0, description="Donation amount, must be positive")
    message: Optional[str] = Field(default=None, max_length=280)
    transaction_reference: str = Field(..., description="Unique ID from the payment provider")
    payment_status: str = Field(default="completed", description="completed | pending | failed")


class SuperchatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    superchat_id: int
    match_id: Optional[int]
    sender_id: Optional[int]
    amount: Decimal
    message: Optional[str]
    payment_status: str
    transaction_reference: str
    created_at: datetime
