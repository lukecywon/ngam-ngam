# ngam backend

FastAPI + SQLModel API for ngam. All amounts are integer sen (RM 12.34 = `1234`).

## Run
```
uv sync
docker compose up -d                                # Postgres on :5432
uv run fastapi dev src/api/main.py --host 0.0.0.0   # docs at http://localhost:8000/docs
```
Tables are created on startup. The database defaults to the compose Postgres; set
`DATABASE_URL` to point elsewhere (see `.env.example`; `uv run --env-file .env ...`).

## Test
```
uv run pytest        # uses in-memory SQLite, no Postgres needed
```

## Contract
After changing `src/api/schemas.py` or routes, re-export the schema for the Android team:
```
uv run python scripts/export_openapi.py   # writes ../docs/openapi.json
```

## Auth
Create or join a group to get a `token`. Send it as `Authorization: Bearer <token>`.
A member belongs to exactly one group.

## Endpoints
| Method | Path | Who | What |
|---|---|---|---|
| POST | `/groups` | anyone | Create a group and join as first member |
| POST | `/groups/join` | anyone | Join by invite code |
| GET | `/me` | member | Your member record |
| GET | `/groups/{id}` | member | Group, invite code, members |
| POST/GET | `/groups/{id}/bills` | member | Add an equal-split bill / list bills |
| GET | `/groups/{id}/balances` | member | Nets per member + suggested transfers |
| POST/GET | `/groups/{id}/settlements` | member | Start paying someone back / list |
| POST | `/settlements/{id}/paid` | payer | `pending -> paid` |
| POST | `/settlements/{id}/confirm` | recipient | `paid -> confirmed` (balances change now) |
