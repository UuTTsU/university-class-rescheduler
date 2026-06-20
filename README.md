# University Class Rescheduler

A Flask web app that reads student exam schedules from an Excel file and finds the 4 optimal 3-hour class time slots (2 in week 1, 2 in week 2) that maximize student attendance across all sessions.

## Setup

```bash
cd class_scheduler
pip install -r requirements.txt
python app.py
```

Open [http://localhost:5000](http://localhost:5000).

## Deploy to Railway

In the Railway dashboard → your service → **Variables**, add:

```
RAILPACK_PYTHON_VERSION=3.11
```

This is required — do not use `runtime.txt` with an exact patch version like `3.11.0` (Railpack has no precompiled binary for it).

Python version is also pinned via `.python_version` and `mise.toml` in the repo.

```bash
brew install railway
railway login
railway init
railway variables --set "RAILPACK_PYTHON_VERSION=3.11"
git push   # if connected to GitHub
railway up # or redeploy from Railway dashboard
```

Railway uses gunicorn (via `Procfile`) in production. Set a `SECRET_KEY` environment variable for session security.

## Input Format

Upload a `.xlsx` file with **no header row**:

| Column A     | Column B  | Column C | Column D |
|--------------|-----------|----------|----------|
| Student name | Exam name | Date     | Time     |

Supported date formats:
- `MM/DD/YYYY` — e.g. `06/22/2026`
- `DD.MM.YY` — e.g. `07.04.26` (April 7, 2026)

All dates must fall within **June 22 – July 5, 2026**.

## Algorithms

1. **Linear Programming (PuLP/CBC)** — finds the provably optimal schedule
2. **CSP enumeration with pruning** — returns up to 5 alternative schedules

## Scheduling Rules

- Week 1 (Jun 22–28): exactly 2 classes
- Week 2 (Jun 29–Jul 5): exactly 2 classes
- Each class is 3 hours, starting between 09:00 and 18:00
- No overlapping classes on the same day
- Students cannot attend if a class overlaps any 1.5-hour exam window

## Project Structure

```
class_scheduler/
├── app.py              # Flask routes
├── parser.py           # Excel parsing, slot generation, conflict matrix
├── solver_lp.py        # PuLP integer linear program
├── solver_csp.py       # Pruned enumeration for alternatives
├── templates/
│   ├── index.html
│   └── results.html
├── Procfile            # Railway: gunicorn app:app
├── mise.toml           # Python 3.11 for Railpack
├── .python-version     # Python 3.11 for Railpack
├── uploads/            # Temporary upload storage
└── requirements.txt
```
