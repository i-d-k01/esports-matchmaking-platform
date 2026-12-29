"""
test_matches.py
---------------
Simulates five matches finishing in a row so the MySQL Elo trigger
(`trg_matches_after_update_elo`) can be demonstrated in real time.

Prerequisites:
  1. MySQL schema loaded (`mysql -u root -p < database/init.sql`)
  2. FastAPI running (`uvicorn main:app --reload`) from backend/

Each POST hits POST /api/matches/{id}/complete with a winner who is
already one of the two players on that seeded match.
"""

import requests

API_BASE = "http://localhost:8000"

# Seeded in database/init.sql (match_id -> winner_id)
MATCH_RESULTS = [
    (1, 1),  # shadowblade vs nova_striker
    (2, 4),  # frostbyte vs ember_queen
    (3, 1),  # shadowblade vs frostbyte
    (4, 2),  # nova_striker vs ember_queen
    (5, 4),  # shadowblade vs ember_queen
]


def complete_match(match_id: int, winner_id: int) -> None:
    url = f"{API_BASE}/api/matches/{match_id}/complete"
    response = requests.post(url, json={"winner_id": winner_id}, timeout=10)
    if response.ok:
        data = response.json()
        print(
            f"[OK] match {match_id} completed — "
            f"winner_id={data.get('winner_id')} status={data.get('status')}"
        )
    else:
        print(f"[FAIL] match {match_id}: HTTP {response.status_code} {response.text}")


def print_leaderboard() -> None:
    response = requests.get(f"{API_BASE}/api/players", timeout=10)
    if not response.ok:
        print(f"[FAIL] could not load leaderboard: HTTP {response.status_code}")
        return

    print("\nLeaderboard after Elo recalculation:")
    print(f"{'#':<4}{'Player':<16}{'Elo'}")
    for i, player in enumerate(response.json(), start=1):
        print(f"{i:<4}{player['username']:<16}{player['elo_rating']}")


if __name__ == "__main__":
    print("Simulating 5 completed matches...\n")
    for match_id, winner_id in MATCH_RESULTS:
        complete_match(match_id, winner_id)
    print_leaderboard()
