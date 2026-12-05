# ngam requirements

Bill splitter for the YTL Hackathon Malaysia: split bills with friends and get paid
back, with Touch 'n Go (TnG) and MAE payment handoff.

- **Feature freeze:** Mon 7 Dec 2026
- **Submission:** morning of Tue 8 Dec 2026
- **Team:** 3. Luke owns the backend (`backend/`); teammates own the Android UI and payments/pitch.

Priority key: **P0** must demo, **P1** should have, **P2** cut first if behind.

## 1. Functional requirements

### 1.1 Groups and joining (P0)
- FR-1.1 A user can create a group. Creating a group returns an invite code.
- FR-1.2 A user can join a group by entering its invite code and a display name.
- FR-1.3 Joining returns a bearer token that identifies the member in later requests.
- FR-1.4 A member can view the group and its member list.
- FR-1.5 There is no real auth (no accounts, passwords or OTP).

### 1.2 Bills (P0)
- FR-2.1 A member can add a bill to a group with a description, total amount, the
  member who paid, and the participants who share it.
- FR-2.2 Bills are split equally: each participant owes `amount // n` sen.
- FR-2.3 The leftover sen (`amount % n`) go one each to the first participants, in
  the order they were given in the request.
- FR-2.4 The shares of a bill always sum exactly to the bill total.
- FR-2.5 Members can list the bills in a group.

### 1.3 Balances (P0)
- FR-3.1 The app shows each member's net balance in the group.
- FR-3.2 A positive net balance means the member is owed money; negative means they owe.
- FR-3.3 The net balances in a group always sum to zero.
- FR-3.4 Only `confirmed` settlements change balances. `pending` and `paid`
  settlements do not.
- FR-3.5 The app shows who should pay whom and how much to settle up.

### 1.4 Settlements (P0)
- FR-4.1 A settlement records a payment from one member (payer) to another (recipient)
  for an amount.
- FR-4.2 Status moves `pending -> paid -> confirmed`. No skipping a step and no going back.
- FR-4.3 Only the payer can mark a settlement `paid` ("I've paid").
- FR-4.4 Only the recipient can mark it `confirmed` ("Confirm received").
- FR-4.5 Members can see the status of every settlement in the group.
- FR-4.6 Manual "I've paid" / "Confirm received" must always work, whether or not
  automatic verification (1.6) exists.

### 1.5 Pay button / payment handoff (P0)
- FR-5.1 For a settlement the user owes, a **Pay** button opens TnG or MAE with the
  amount prefilled where possible.
- FR-5.2 Payments are peer to peer. Money never passes through our server or a payment
  gateway; the backend only records state.
- FR-5.3 If a prefilled handoff is not possible, the app falls back to opening the app
  (or showing the amount/QR) and the user pays manually, then taps "I've paid".

### 1.6 Notification-based verification (P2, optional)
- FR-6.1 On Android, a `NotificationListenerService` may read TnG/MAE payment
  notifications and suggest or auto-mark a matching settlement as `paid`/`confirmed`.
- FR-6.2 It is optional and first in the cut order. The manual flow (FR-4.6) remains.

### 1.7 Debt simplification (P2)
- FR-7.1 Basic "who pays whom" suggestions are enough. Advanced debt simplification
  is out of scope and second in the cut order.

## 2. Non-functional requirements
- NFR-1 Money is stored and computed as **integer sen**. Never floats, including in
  intermediate maths.
- NFR-2 Backend: FastAPI + SQLModel (uv, Python 3.14) with Postgres (via `docker compose`).
- NFR-3 Client: native Android (needed for notification-based verification).
- NFR-4 The OpenAPI schema (`docs/openapi.json`, exported from
  `backend/src/api/schemas.py`) is the contract with the Android team. Re-export it after
  any contract change and tell the team about breaking changes.
- NFR-5 Secrets live in `.env` and are never committed.
- NFR-6 Split and balance maths have tests.
- NFR-7 The backend should be hostable for the demo, but a hosted backend is last in
  the cut order (a local/LAN backend is acceptable).
- NFR-8 Build the smallest thing that demos well; no speculative abstraction.

## 3. Out of scope
- Itemised (per-item) splits
- Advanced debt simplification
- Real authentication / user accounts
- Handling money through our server or a payment gateway

## 4. Cut order if behind
1. Notification-based verification
2. Debt simplification
3. Itemised splits
4. Hosted backend

## 5. Open questions (verify on a real device before relying on them)
- Do TnG / MAE support deep links, or a DuitNow QR with a prefilled amount?
- Can a `NotificationListenerService` parse real TnG / MAE payment notifications?

## 6. Demo flow (acceptance)
1. Create a group, share the invite code, two friends join.
2. Add a bill (e.g. RM 100.00 dinner split three ways: 3334 / 3333 / 3333 sen).
3. Balances show who owes whom; nets sum to zero.
4. A friend taps **Pay**, TnG/MAE opens with the amount, they pay and tap "I've paid".
5. The recipient taps "Confirm received"; balances update to zero.

## 7. Development workflow
- DW-1 Feature work goes on a branch named `features/<name>`, e.g. `features/settlements`.
- DW-2 Docs-only changes need no new branch; commit them to `main`.
- DW-3 Branch names never contain "claude" or any other agent or tool name.
