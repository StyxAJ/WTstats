# WarLog

**Which planes will I actually face?**

A War Thunder aircraft reference API. Give it an aircraft and it returns every
plane you can realistically meet in an Air Realistic Battles lobby, based on the
game's standard ±1.0 battle-rating bracket — a 4.7 aircraft faces everything from
3.7 to 5.7.

Players fly without knowing what they are up against. Battle Rating drives
matchmaking, but the information is scattered across a wiki and impossible to
compare side by side. This makes it queryable.

**Status: Phase 1 backend — complete and tested.** Frontend is next.

---

## Why it exists

`GET /planes/{id}/matchups` is the point of the project. It returns the computed
bracket alongside every opponent, grouped by nation, with full performance stats
inlined so a side-by-side comparison needs no follow-up request:

```json
{
  "plane": { "id": 18, "name": "P-51D-5", "battle_rating": 4.7, "...": "..." },
  "br_min": 3.7,
  "br_max": 5.7,
  "total_matchups": 16,
  "by_nation": {
    "Germany": [
      {
        "id": 14, "name": "Bf 109 F-4", "battle_rating": 4.0,
        "plane_type": "fighter", "top_speed_kph": 650,
        "climb_rate_ms": 17.8, "turn_time_s": 20.5,
        "armament": ["1x 20mm MG 151", "2x 7.92mm MG 17"]
      }
    ]
  }
}
```

Opponents are deliberately **not** filtered by nation. Air RB teams are mixed, so
you can and do meet your own nation's aircraft on the other side; grouping by
nation is for readability, not exclusion.

---

## Stack

| | |
|---|---|
| API | FastAPI |
| Database | SQLite via SQLAlchemy (swap to Postgres with one env var) |
| Validation | Pydantic v2 |
| Tests | pytest + `fastapi.testclient` |

---

## Endpoints

```
GET    /planes/{id}/matchups     which aircraft this plane can face
GET    /planes/{id}/stats        your K/D and win rate in this aircraft

POST   /planes/                  create
GET    /planes/                  list, with filters
GET    /planes/{id}              detail
PUT    /planes/{id}              partial update
DELETE /planes/{id}              delete

POST   /battles/                 log a sortie
GET    /battles/                 list, optional ?plane_id=
GET    /battles/{id}             detail
PUT    /battles/{id}             partial update
DELETE /battles/{id}             delete
```

Filters on `GET /planes/`, all optional and freely combinable:
`nation`, `plane_type`, `br_min`, `br_max`, `rank`.

```
GET /planes/?nation=USA&plane_type=fighter&br_min=3.7&br_max=5.7
```

---

## Running it locally

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
```

Enable the secret-blocking pre-commit hook (once per clone):

```bash
git config core.hooksPath .githooks
```

Seed the database (run from the repo root):

```bash
python -m backend.app.seed_data.seed
```

Safe to re-run — aircraft are matched by name, so it updates what changed and
inserts what is new, leaving your battle log intact. Use `--reset` to drop
everything and start clean (this deletes logged battles too).

Start the API:

```bash
uvicorn backend.app.main:app --reload
```

Interactive docs at <http://127.0.0.1:8000/docs>.

Run the tests:

```bash
pytest backend/tests -v
```

---

## Configuration

Everything has a working default; the project runs with no `.env` at all. Copy
`.env.example` to `.env` to override.

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./wtstats.db` | Any SQLAlchemy URL. Point it at Postgres to switch databases without code changes. |

---

## About the data

The 34 seeded aircraft in `backend/app/seed_data/planes.json` are **hand-curated
approximations** of in-game values, captured at one point in time. Gaijin
rebalances battle ratings most patches. Treat this as a reference set that makes
the matchup logic demonstrable — not as an authoritative stat card. It is
deliberately curated rather than scraped, which sidesteps the licensing question
around community datasets entirely.

The set is spread across eight nations and BR 1.0–10.7, with two edge cases
included on purpose: an aircraft at the bottom of the BR range (the bracket must
clamp rather than go negative) and one isolated at the top (its bracket is
genuinely empty).

---

## Notes on the implementation

**The rounding in `br_bracket` is load-bearing, not cosmetic.** Battle ratings are
not exactly representable in binary floating point: `2.7 - 1.0` evaluates to
`1.7000000000000002`, fractionally *above* 1.7. An unrounded lower bound silently
excludes every aircraft sitting exactly on the boundary. This affects the real
in-game ratings 1.3, 2.7 and 8.3 — but *not* 4.7, so a test written only against
the obvious 4.7 example passes while the feature is broken. The suite pins the
regression to the ratings that actually break.

The bracket maths lives in `backend/app/services/matchups.py` as plain functions
rather than route handlers, so a future assistant layer can call the same code
instead of reimplementing the query.

---

## Deviations from the original spec

- **SQLite/SQLAlchemy, not MongoDB/Motor.** Chosen to reuse working code and avoid
  running an external service. `DATABASE_URL` keeps the migration path open.
- **`BattleLog`, not `Match`.** A logged battle sitting next to a *matchup* reads
  as the same concept when it is the opposite one. The rename removes the
  collision with `/planes/{id}/matchups`.
- **Seed data is JSON, not CSV.** `armament` is a list; JSON carries that natively
  and drops a pandas dependency.
- **No `url` field.** The original CSV carried wiki links for 10 aircraft. Rather
  than invent 34 URLs that may not resolve, the field is omitted until real ones
  are sourced.

---

## Secrets policy

No credential is ever committed. Three layers enforce it:

1. **`.gitignore`** covers every `.env` variant (`.env`, `.env.local`,
   `.env.production`, …), private keys and certificates (`*.pem`, `*.key`,
   `*.p12`, `id_rsa`), and credential files (`credentials.json`,
   `service-account*.json`, `.netrc`). `.env.example` is the one deliberate
   exception — it documents variable *names* with dummy values.
2. **`.githooks/pre-commit`** checks what is actually staged, so `git add -f`
   and keys pasted straight into source are caught too. It blocks
   Anthropic/OpenAI, GitHub, AWS, Slack and Google key formats, private-key
   blocks, and hardcoded credential assignments. Bypass a false positive with
   `git commit --no-verify`.
3. **Runtime config comes from the environment.** `DATABASE_URL` is read with
   `os.getenv()` and has a working default, so nothing sensitive needs to exist
   in the repo for the project to run.

When Phase 2 adds an LLM API key, it goes in `.env` and is documented by name
only in `.env.example`.
