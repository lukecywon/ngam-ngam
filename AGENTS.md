# AGENTS.md

Instructions for AI coding agents working on **ngam**.

## Project
Bill splitter for the YTL Hackathon Malaysia: split bills with friends and get paid
back, with Touch 'n Go (TnG) and MAE payment handoff.

- Team of 3. **Submit the morning of Tue 8 Dec 2026.** Feature freeze Mon 7 Dec.
- Luke owns the backend. Teammates own the Android UI and payments/pitch.
- Hackathon rules of thumb: smallest thing that demos well; no speculative abstraction.

## Layout
- `backend/` FastAPI + SQLModel backend (uv, Python 3.14, Postgres)
- `android/` native Android app
- `docs/` shared docs, including the exported `openapi.json`

## Commands (run inside `backend/`)
```
uv sync
uv run fastapi dev src/api/main.py --host 0.0.0.0   # docs at http://localhost:8000/docs
uv run pytest
uv run python scripts/export_openapi.py             # after any contract change
docker compose up -d                                # Postgres
```

## Decisions (do not revisit without the team)
- Payments are peer to peer. Money never passes through our server or a gateway;
  the backend only records state.
- Money is **integer sen**. Never floats, including in intermediate maths.
- No real auth: join by invite code, get a bearer token.
- Native Android, because notification-based verification needs it. That verification
  is optional; manual "I've paid" / "Confirm received" must always work.

## Domain rules
- Equal split: `amount // n` each; the leftover sen go one each to the first
  participants in request order. Shares must sum to the bill total.
- Settlement status: `pending -> paid -> confirmed`, no skipping or going back.
  The payer marks `paid`; the recipient marks `confirmed`.
- Only `confirmed` settlements change balances.
- Positive net balance = is owed money. Nets in a group sum to zero.

## API contract
The OpenAPI schema is the contract with the Android team. Change Pydantic models in
`backend/src/api/schemas.py` deliberately, re-export `docs/openapi.json`, and tell the
team about breaking changes.

## Scope
- In: create/join group, equal-split bills, balances, Pay button opening TnG/MAE with
  the amount prefilled, settlement tracking.
- Out: itemised splits, advanced debt simplification, real auth.
- Cut order if behind: notification verification, simplification, itemised splits,
  hosted backend.

## Open questions
- Do TnG/MAE support deep links or a DuitNow QR with a prefilled amount?
- Can a NotificationListenerService parse real payment notifications?

Do not assume either works until it has been tested on a device.

## Conventions
- Keep secrets in `.env` (ignored). Never commit them.
- Add tests for any split or balance maths.
- Commit only when asked.

## Branches
- Feature work goes on a branch named `features/<name>`, e.g. `features/settlements`.
- Docs-only changes need no new branch; commit them to `main`.
- Never use "claude" (or any agent or tool name) in a branch name.
