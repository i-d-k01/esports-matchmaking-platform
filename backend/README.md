# Esports Matchmaking & Tournament Bracket Engine

Tournament brackets + automated Elo ratings + a live-stream Superchat
overlay, built with MySQL, FastAPI, and vanilla HTML/JS.

## 1. Project Structure

```
esports-platform/
├── database/
│   └── init.sql              # DB creation, tables, Elo trigger, seed data
├── backend/
│   ├── main.py                # FastAPI app: REST + webhook + WebSocket
│   ├── database.py            # SQLAlchemy engine + get_db() dependency
│   ├── models.py               # SQLAlchemy ORM models
│   ├── schemas.py              # Pydantic request/response schemas
│   ├── ws_manager.py           # WebSocket connection manager
│   └── requirements.txt
├── frontend/
│   └── index.html              # Stream player, leaderboard, superchat form/overlay
└── README.md
```

## 2. What each piece does

- **`database/init.sql`** — Creates the `esports_db` database and the
  `users`, `tournaments`, `matches`, `superchats` tables, plus a MySQL
  `TRIGGER` (`trg_matches_after_update_elo`) that recalculates both
  players' Elo ratings automatically whenever a match's `winner_id`
  is set.
- **`backend/database.py`** — Sets up a SQLAlchemy connection pool and
  exposes `get_db()` as a FastAPI dependency, so each request gets its
  own session that's always closed (no leaked connections).
- **`backend/main.py`** — REST endpoints for players/leaderboard and
  tournament brackets, a `POST /api/matches/{id}/complete` endpoint that
  triggers Elo recalculation, a mock payment webhook at
  `POST /api/webhook/superchat` that writes ACID-safe donation records,
  and a `WS /ws/overlay` WebSocket that broadcasts new superchats to
  every connected viewer in real time.
- **`frontend/index.html`** — An embedded Twitch player, a leaderboard
  fetched via the Fetch API, a superchat submission form, and a
  WebSocket listener that pops up an animated superchat card over the
  video when a donation event arrives.

## 3. Execution Steps

### Step 1 — Install and start MySQL
Make sure MySQL Server is installed and running locally. Then load the schema:

```bash
mysql -u root -p < database/init.sql
```

This creates the `esports_db` database, all four tables, the Elo
trigger, and a few sample rows so the leaderboard isn't empty on first run.

### Step 2 — Set up the Python backend

```bash
cd backend
python -m venv venv

# Activate the virtual environment
source venv/bin/activate        # macOS/Linux
venv\Scripts\activate           # Windows

pip install -r requirements.txt
```

### Step 3 — Configure database credentials
`database.py` reads credentials from environment variables (with
sensible local defaults). Set these if your MySQL setup differs from
`root` / `password` / `localhost`:

```bash
export DB_USER=root
export DB_PASSWORD=your_password
export DB_HOST=localhost
export DB_PORT=3306
export DB_NAME=esports_db
```

(On Windows, use `set VAR=value` instead of `export`.)

### Step 4 — Run the FastAPI server

```bash
uvicorn main:app --reload
```

The API is now live at `http://localhost:8000`. Interactive API docs
are auto-generated at `http://localhost:8000/docs`.

### Step 5 — Open the frontend
In a **new terminal**, from the `frontend/` folder, start a simple
static file server (opening `index.html` directly can cause CORS/file
issues with fetch/WebSocket):

```bash
cd frontend
python -m http.server 5500
```

Then open your browser to:

```
http://localhost:5500
```

You should see the live stream, the leaderboard populated from MySQL,
and the "Overlay: connected" badge once the WebSocket link is established.

### Step 6 — Try it end-to-end
1. Fill in the Superchat form (amount + optional message) and submit.
   This calls the mock webhook, which writes a row to `superchats` and
   broadcasts a WebSocket event — you'll see the animated popup appear
   over the video immediately.
2. Test the Elo trigger via the interactive docs (`/docs`): call
   `POST /api/matches/{match_id}/complete` with a body like
   `{"winner_id": 1}` for one of the seeded matches, then refresh the
   leaderboard — both players' Elo ratings will have updated automatically.

### Troubleshooting
- **"Access denied for user"** — double-check the `DB_USER`/`DB_PASSWORD`
  env vars match your local MySQL setup.
- **WebSocket stuck on "reconnecting…"** — confirm `uvicorn` is running
  and that `WS_URL` in `index.html` matches your backend's host/port.
- **CORS errors in the browser console** — make sure you're loading the
  frontend via `http://localhost:5500` (a real HTTP server), not via
  `file://`.
