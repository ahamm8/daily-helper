# Daily Helper

A personal iPhone app that cuts down daily decisions. Single user (the owner), not a public product.

## Stack

- `frontend/`: Expo, blank **JavaScript** template (not TypeScript). Runs in Expo Go on an iPhone.
- `backend/`: Python FastAPI, virtualenv in `backend/.venv`. SQLite for storage.
- Dev machine: Windows, PowerShell.
- The phone reaches the backend over home Wi-Fi: run FastAPI on `0.0.0.0`, and keep the backend URL in one config spot in the frontend.

## About the owner

EE student. Knows Python and Java better than JavaScript. Must understand every part of this codebase well enough to explain it in an interview.

## Ground rules

- **No AI/LLM API calls anywhere.** All decision logic is rule-based code.
- Explain design decisions in chat in short plain-English blurbs. Do **not** put long explanatory comments in the code.
- Keep it simple. Prefer the standard library and well-known libraries over clever abstractions.
- Work in small steps. Commit after each working step with a clear message.
- Decision logic lives in pure-Python modules (no DB, no HTTP) with pytest unit tests.
- Build and test the backend first, then the frontend.

## Roadmap

Priority order (changed 2026-12-12): get the app working anywhere on the phone, then the planner, then outfit details.

- **V1: Outfit picker (built).** Wardrobe CRUD in SQLite, today's weather from Open-Meteo (Athens, GA), manual formality choice, rule-based picker with reasons, "Wear this", "Reroll", laundry tracking.
- **Deploy.** Host the backend online so the app works away from home Wi-Fi; protect it with an API key.
- **V2: Planner.** Tasks (optional due date, duration, priority 1-3, category, recurring) and events, entered through a Google Calendar-style add/edit screen.
- **V3: Google Calendar sync.** Also replaces the manual formality choice with calendar data.
- **V4: Greedy time-block scheduler.** Fits tasks into free calendar time.
- **V5: Morning notification and polish.**
- **Backlog:** photos for clothing items, outfit picker refinements.

## Commands (PowerShell, from `backend/`)

- Run API for the phone: `.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload`
- Tests: `.venv\Scripts\python -m pytest`
- API docs in a browser: `http://<PC-LAN-IP>:8000/docs`

## Commands (PowerShell, from `frontend/`)

- Start Expo, then scan the QR code with the iPhone camera: `npx expo start`
- Backend URL lives only in `frontend/config.js`. Update it if the PC's LAN IP changes.
- `frontend/constants.js` mirrors the backend's type/color lists in `backend/picker.py`. Keep them in sync.
