# File: backend/main.py
import asyncio
import random
import re
from collections import defaultdict
from typing import List

from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from database import get_db, SessionLocal
import models
import schemas
from ws_manager import manager

app = FastAPI(title="Esports Matchmaking & Tournament Bracket Engine")
leaderboard_task = None


async def match_queue_entry(queue_id: int, username: str, user_id: int):
    """Mark a queued player as matched after a 5-second wait and notify all clients."""
    await asyncio.sleep(5)
    db = SessionLocal()
    try:
        entry = (
            db.query(models.MatchmakingQueue)
            .filter(
                models.MatchmakingQueue.queue_id == queue_id,
                models.MatchmakingQueue.status == "waiting",
            )
            .first()
        )
        if not entry:
            return
        entry.status = "matched"

        # Give newly matched score-0 players an initial boost so they appear on the leaderboard
        player = db.query(models.User).filter(models.User.user_id == user_id).first()
        if player and player.elo_rating == 0:
            player.elo_rating = 1550

        db.commit()
        await manager.broadcast_json({
            "event": "queue_matched",
            "queue_id": queue_id,
            "username": username,
            "user_id": user_id,
        })
        await manager.broadcast_json({"event": "queue_updated"})
    except SQLAlchemyError:
        db.rollback()
    finally:
        db.close()


async def update_leaderboard_loop():
    """Simulate live match Elo changes across top leaderboard players every 5 seconds."""
    while True:
        await asyncio.sleep(5)
        db = SessionLocal()
        try:
            players = (
                db.query(models.User)
                .order_by(models.User.elo_rating.desc())
                .limit(15)
                .all()
            )
            deltas = {str(p.user_id): 0 for p in players}
            if len(players) > 1:
                shuffled = random.sample(players, len(players))
                inc_count = max(1, len(players) // 3)
                dec_count = max(1, len(players) // 3)

                for player in shuffled[:inc_count]:
                    delta = random.randint(12, 35)
                    player.elo_rating += delta
                    deltas[str(player.user_id)] = delta

                for player in shuffled[inc_count:inc_count + dec_count]:
                    old_rating = player.elo_rating
                    player.elo_rating = max(0, old_rating - random.randint(10, 28))
                    deltas[str(player.user_id)] = player.elo_rating - old_rating

            db.commit()
            await manager.broadcast_json({"event": "leaderboard_update", "deltas": deltas})
        except SQLAlchemyError:
            db.rollback()
        finally:
            db.close()


@app.on_event("startup")
async def start_leaderboard_loop():
    global leaderboard_task
    leaderboard_task = asyncio.create_task(update_leaderboard_loop())


@app.on_event("shutdown")
async def stop_leaderboard_loop():
    if leaderboard_task:
        leaderboard_task.cancel()
        try:
            await leaderboard_task
        except asyncio.CancelledError:
            pass


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/stats", response_model=schemas.StatsOut)
def get_stats(db: Session = Depends(get_db)):
    u_cnt = db.query(func.count(models.User.user_id)).scalar() or 0
    t_cnt = db.query(func.count(models.Tournament.tournament_id)).scalar() or 0
    m_cnt = db.query(func.count(models.Match.match_id)).scalar() or 0
    q_cnt = db.query(func.count(models.MatchmakingQueue.queue_id)).scalar() or 0
    s_cnt = db.query(func.count(models.Superchat.superchat_id)).scalar() or 0

    waiting = (
        db.query(func.count(models.MatchmakingQueue.queue_id))
        .filter(models.MatchmakingQueue.status == "waiting")
        .scalar() or 0
    )
    matched = (
        db.query(func.count(models.MatchmakingQueue.queue_id))
        .filter(models.MatchmakingQueue.status == "matched")
        .scalar() or 0
    )
    completed_m = (
        db.query(func.count(models.Match.match_id))
        .filter(models.Match.status == "completed")
        .scalar() or 0
    )
    pool = (
        db.query(func.sum(models.Superchat.amount))
        .filter(models.Superchat.payment_status == "completed")
        .scalar() or 0
    )

    return {
        "total_records": u_cnt + t_cnt + m_cnt + q_cnt + s_cnt,
        "total_users": u_cnt,
        "waiting_in_queue": waiting,
        "matched_in_queue": matched,
        "completed_matches": completed_m,
        "superchat_pool": float(pool),
    }


@app.get("/api/players", response_model=List[schemas.UserOut])
def get_players(db: Session = Depends(get_db)):
    return (
        db.query(models.User)
        .order_by(models.User.elo_rating.desc(), models.User.user_id.desc())
        .limit(15)
        .all()
    )


@app.get("/api/players/{user_id}", response_model=schemas.UserOut)
def get_player(user_id: int, db: Session = Depends(get_db)):
    player = db.query(models.User).filter(models.User.user_id == user_id).first()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    return player


@app.get("/api/tournaments", response_model=List[schemas.TournamentOut])
def get_tournaments(db: Session = Depends(get_db)):
    return db.query(models.Tournament).limit(50).all()


@app.get("/api/tournaments/{tournament_id}/bracket")
def get_bracket(tournament_id: int, db: Session = Depends(get_db)):
    tournament = db.query(models.Tournament).filter(
        models.Tournament.tournament_id == tournament_id
    ).first()
    if not tournament:
        raise HTTPException(status_code=404, detail="Tournament not found")

    matches = (
        db.query(models.Match)
        .filter(models.Match.tournament_id == tournament_id)
        .order_by(models.Match.round_number, models.Match.match_id)
        .all()
    )

    rounds = defaultdict(list)
    for m in matches:
        rounds[m.round_number].append(schemas.MatchOut.model_validate(m).model_dump())

    return {
        "tournament": schemas.TournamentOut.model_validate(tournament).model_dump(),
        "rounds": rounds,
    }


@app.post("/api/matches/{match_id}/complete", response_model=schemas.MatchOut)
def complete_match(match_id: int, payload: schemas.MatchCompleteRequest, db: Session = Depends(get_db)):
    match = db.query(models.Match).filter(models.Match.match_id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    if payload.winner_id not in (match.player1_id, match.player2_id):
        raise HTTPException(status_code=400, detail="winner_id must be one of the two players in this match")

    try:
        match.winner_id = payload.winner_id
        match.status = "completed"
        db.commit()
        db.refresh(match)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to complete match")

    return match


@app.get("/api/matchmaking/queue", response_model=List[schemas.MatchmakingQueueDetailOut])
def get_matchmaking_queue(db: Session = Depends(get_db)):
    """Returns the 12 most recent matchmaking queue entries joined with player info."""
    rows = (
        db.query(models.MatchmakingQueue, models.User)
        .join(models.User, models.MatchmakingQueue.user_id == models.User.user_id)
        .order_by(models.MatchmakingQueue.queue_id.desc())
        .limit(12)
        .all()
    )
    return [
        {
            "queue_id": q.queue_id,
            "user_id": u.user_id,
            "username": u.username,
            "elo_rating": u.elo_rating,
            "status": q.status,
            "joined_at": q.joined_at,
        }
        for q, u in rows
    ]


@app.post("/api/matchmaking/join", response_model=schemas.MatchmakingQueueOut)
async def join_matchmaking_queue(payload: schemas.MatchmakingJoinRequest, db: Session = Depends(get_db)):
    if payload.username is not None:
        username = payload.username.strip()
        if not username:
            raise HTTPException(status_code=422, detail="username cannot be blank")
        player = db.query(models.User).filter(models.User.username == username).first()
        if not player:
            safe_slug = re.sub(r"[^a-zA-Z0-9_]", "_", username.lower())
            player = models.User(
                username=username,
                email=f"{safe_slug}_{random.randint(100, 999)}@esports.local",
                elo_rating=0,
            )
            db.add(player)
            try:
                db.flush()
            except SQLAlchemyError:
                db.rollback()
                raise HTTPException(status_code=409, detail="Could not create player with that username")
    elif payload.user_id is not None:
        player = db.query(models.User).filter(models.User.user_id == payload.user_id).first()
        if not player:
            raise HTTPException(status_code=404, detail="Player not found")
    else:
        raise HTTPException(status_code=422, detail="Provide username or user_id")

    already_waiting = (
        db.query(models.MatchmakingQueue)
        .filter(
            models.MatchmakingQueue.user_id == player.user_id,
            models.MatchmakingQueue.status == "waiting",
        )
        .first()
    )
    if already_waiting:
        raise HTTPException(status_code=409, detail="Player is already waiting in the queue")

    entry = models.MatchmakingQueue(user_id=player.user_id, status="waiting")

    try:
        db.add(entry)
        db.commit()
        db.refresh(entry)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to join matchmaking queue")

    await manager.broadcast_json({"event": "queue_updated"})
    asyncio.create_task(match_queue_entry(entry.queue_id, player.username, player.user_id))
    return entry


@app.post("/api/webhook/superchat", response_model=schemas.SuperchatOut)
async def superchat_webhook(payload: schemas.SuperchatCreate, db: Session = Depends(get_db)):
    existing = (
        db.query(models.Superchat)
        .filter(models.Superchat.transaction_reference == payload.transaction_reference)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="This transaction has already been processed")

    superchat = models.Superchat(
        match_id=payload.match_id,
        sender_id=payload.sender_id,
        amount=payload.amount,
        message=payload.message,
        payment_status=payload.payment_status,
        transaction_reference=payload.transaction_reference,
    )

    try:
        db.add(superchat)
        db.commit()
        db.refresh(superchat)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not record superchat (transaction rolled back)")

    sender_name = (payload.sender_name or "").strip() or "Anonymous"
    if not payload.sender_name and superchat.sender_id:
        sender = db.query(models.User).filter(models.User.user_id == superchat.sender_id).first()
        if sender:
            sender_name = sender.username

    if superchat.payment_status == "completed":
        await manager.broadcast_json({
            "event": "superchat",
            "superchat_id": superchat.superchat_id,
            "sender_name": sender_name,
            "amount": float(superchat.amount),
            "message": superchat.message,
            "match_id": superchat.match_id,
        })

    return superchat


@app.websocket("/ws/overlay")
async def overlay_socket(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/")
def root():
    return {"status": "ok", "service": "esports-matchmaking-api"}
