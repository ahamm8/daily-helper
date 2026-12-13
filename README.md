# Daily Helper

A personal iPhone app that cuts down the small decisions in a day: **what to wear**, **what's next**, and **when to do my tasks**. It is built for one user (me), runs in Expo Go, and costs $0 to host.

All decision logic is **rule-based Python**: no AI or LLM calls. Every suggestion comes with a plain-English reason, so the app's choices can always be explained.

## What it does

| Tab | What you see |
|---|---|
| **Today** | What's on now or next, the weather, an outfit picked automatically (swap any piece, or pick your own), and the to-do list. Nothing to select. |
| **Planner** | A day timeline of events plus **suggested time blocks** for tasks (dashed), with "Lock in" to make them real events. A **Week** view shows Mon–Sun events and tasks, with task hours vs. free time per day. |
| **Wardrobe** | Clothing items with warmth, formality, color, rain-OK and an optional photo. Tracks what's in the laundry. |
| **Settings** | Google Calendar connection, working hours for the scheduler, and morning-notification times. |

A **morning notification** summarizes the day: weather, first event and to-do count.

## Architecture

```
iPhone (Expo Go, React Native JS)
   │  HTTPS + X-API-Key header
   ▼
FastAPI backend on Render (free tier)
   ├── Postgres on Supabase  (SQLite locally and in tests)
   ├── Supabase Storage      (private bucket for clothing photos)
   ├── Google Calendar API   (two-way sync, OAuth)
   └── Open-Meteo → weather.gov (forecast, with fallback)

GitHub Actions cron ──ping every 10 min──▶ keeps the free server awake 5 AM–midnight
```

### Backend layout (`backend/`)

The code is split by responsibility, so the logic can be tested without a database or network:

- **Pure decision logic.** No database, no HTTP; each module has its own pytest tests.
  - `picker.py`: outfit rules.
  - `formality.py`: casual / class / dressy from today's events.
  - `scheduler.py`: greedy time-blocking.
  - `agenda.py`: what shows on a day or week.
  - `recurrence.py`: repeat rules.
  - `brief.py`: morning-summary text.
  - `rrule.py` and `gcal_convert.py`: translating to and from Google's format.
- **Storage.**
  - `db.py`: tables and migrations.
  - `events_db.py`, `tasks_db.py`, `settings_store.py`, `google_store.py`.
- **Routers.** These are thin: they validate input, call the logic, and return JSON.
  - `wardrobe_api.py`, `agenda_api.py`, `events_api.py`, `tasks_api.py`, `plan_api.py`, `photos_api.py`, `settings_api.py`, `google_api.py`.
- **External services.**
  - `weather.py`: Open-Meteo, then weather.gov.
  - `google_client.py` and `gsync.py`: the Google Calendar client and sync.
  - `photo_store.py`: Supabase Storage.
- **Cross-cutting.**
  - `schemas.py`: Pydantic request and response models.
  - `auth.py`: API key check.
  - `clock.py`: local time zone.
  - `token_crypto.py`: encrypts the Google token.
  - `main.py`: builds the app.

### Frontend layout (`frontend/`)

- `App.js`: four tabs, using plain `useState` (no navigation library).
- `screens/`: one file per tab.
- `components/`: reusable pieces (outfit card, task row, timeline, week view, plan sheet).
- `api.js`: every backend call in one place.
- `config.js`: the backend URL and key, read from `EXPO_PUBLIC_` environment variables.
- `notifications.js`: schedules the morning notifications.
- `photos.js`: takes or picks a photo and resizes it.

## Key design decisions

**1. Rules instead of AI.**
- **Why:** the goal is fewer decisions I can trust. Rules are predictable, testable and explainable, and every pick shows why it was chosen.
- **Trade-off:** the rules only know what I've encoded.

**2. The outfit picker filters, then scores.**
- **Filter:** each slot (top, bottom, outerwear, shoes) gets a warmth target from the day's average temperature. Outerwear uses the low. Items must be within ±1 of the warmth target and ±1 of the formality target. If rain is likely, shoes and outerwear must be rain-OK, and tops and bottoms must be clean. If nothing clean fits, a worn item is used with a note.
- **Score:** `−2·|warmth gap| − |formality gap| + days since worn / 7`, with days since worn capped at 14. Warmth matters most, and the last term rotates clothes.
- **Combine:** every combination of candidates is scored, with at most one bold color per outfit. "Reroll" steps to the next-best outfit.

**3. Formality is inferred, not chosen.**
- A dressy keyword ("interview", "career fair", …) wins.
- Otherwise, 2 or more classes today means "class"; anything less means "casual".
- Keywords match whole words only, so "informal" doesn't count as "formal".

**4. A greedy scheduler (earliest deadline first).**
- **Free time:** working hours minus events, padded by a break on each side.
- **Order:** overdue tasks, then by deadline, then priority, then shorter tasks first.
- **Placement:** each task goes in the earliest gap that ends before its due time. Long tasks split into chunks of at least 30 minutes, without leaving tiny leftovers.
- **Work ahead:** leftover time goes to tasks due within 7 days.
- **Across days:** remaining minutes carry from day to day, so a task planned today isn't suggested again tomorrow.
- **Why greedy:** it's fast, predictable and easy to explain. Earliest-deadline-first is a classic scheduling strategy. It doesn't search for a globally optimal plan, which is fine for one person's day.

**5. Repeating events are stored as one row per occurrence.**
- **Why:** it makes "edit only this one / this and following / all" simple database operations. "This and following" ends the old series and starts a new one.
- **Cost:** more rows, so every series needs an end date and is capped at 1 year.
- **Tasks are different:** a repeating task is a single row whose due date rolls forward when it's done. A missed routine (gym) moves to its next day, while a one-off task stays overdue until it's finished.

**6. Two-way Google Calendar sync uses write-through, then reconcile.**
- **Writes:** when connected, every change goes to Google first, so Google is the source of truth.
- **Reads:** a windowed pull (30 days back, 400 days ahead) reconciles local rows by `(google_id, date)` in one transaction. It runs at most every 5 minutes, or on pull-to-refresh.
- **Unsupported rules:** Google repeat rules the app can't express are marked `custom` and stay read-only for "following" edits.
- **Testing:** tests run against an in-memory fake Google (`tests/fake_google.py`). The fake models a real quirk of the calendar standard: a series' first date always counts as an occurrence. That quirk caused a real bug, found in a live test.

**7. Explicit migrations.**
- `create_all` never changes existing tables.
- Schema changes are listed in `db.MIGRATIONS` and tracked in a `schema_version` table, so the live database upgrades itself safely on deploy.

**8. One clock, one time zone.**
- The server runs in UTC, but my day is in Eastern time.
- All of "today" and "now" goes through `clock.py`, which tests can replace with a fixed time.

**9. $0 hosting, with its trade-offs.**
- **Setup:** Render's free tier, Supabase's free Postgres (through the IPv4 session pooler, because Render has no IPv6), and EAS Update to ship app changes to Expo Go.
- **Cold starts:** a free server sleeps after 15 idle minutes, so a GitHub Actions cron pings it from 5 AM to midnight (about 590 of the 750 free hours a month). The Planner also shows a cached copy while the server wakes.
- **No server push:** Expo Go can't receive server push notifications without a paid developer account. So the phone schedules **local** notifications for the next 7 mornings each time the app opens. Mornings more than 2 days out get a generic line, because the text is fixed at scheduling time.

**10. Weather fallback.**
- Free weather APIs rate-limit shared cloud IP addresses.
- The server tries Open-Meteo, then the National Weather Service, then the last good forecast. The error names which source failed and how.

**11. Security for a single-user app.**
- **API key:** every endpoint except health checks and the Google callback needs an API key, compared in constant time.
- **Google sign-in:** OAuth uses a one-time `state` value. The refresh token is encrypted at rest with Fernet.
- **Photos:** they live in a private bucket, and the phone only ever gets 1-hour signed links.
- **Secrets:** they live only in Render and EAS environment variables, never in the repo.

## Running locally (Windows PowerShell)

Backend (from `backend/`):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Without `DATABASE_URL`, it uses a local SQLite file. Without `API_KEY`, the key check is off. API docs are at `http://<PC-LAN-IP>:8000/docs`.

Frontend (from `frontend/`):

```powershell
npm install
copy .env.example .env.local   # point EXPO_PUBLIC_API_URL at your PC's LAN IP
npx expo start                 # scan the QR code with the iPhone camera
```

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

Over 200 tests cover the pure logic modules and every endpoint through FastAPI's test client. They use a temporary SQLite database. Google Calendar and Supabase Storage are replaced by in-memory fakes, so tests never touch real services.

## Deployment

- **Backend:** `render.yaml` defines the Render web service.
  - Environment variables: `DATABASE_URL`, `API_KEY`, `TOKEN_KEY`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`.
  - Pushing to `main` redeploys it, and migrations run on startup.
- **App:** `eas update --channel production --environment production` publishes to Expo Go.
- **Keep-awake:** `.github/workflows/keep-awake.yml`, using the repository variable `BACKEND_URL`.

## Known limitations

- **Notifications:** they depend on opening the app every few days. If you don't, the scheduled notifications run out.
- **Scheduler:** it plans one day at a time, greedily. It won't move a task earlier to make room for a later, tighter one.
- **Laundry log:** a logged outfit can't be undone from Today.
