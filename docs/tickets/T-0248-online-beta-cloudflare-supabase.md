---
id: T-0248
title: Online beta without ZeroTier — Cloudflare Tunnel, Supabase accounts approved by the host
status: open
owner: orchestrator
scope: mixed
created: 2026-12-08
---

## Goal

Players join a game from an ordinary web address in their browser — no ZeroTier, no software to install.
Everyone signs up with an e-mail and a password; a new account can play only after the host approves it.
After logging in a player lands back on their own seat. A public landing page shows the trailer and a
"Play" button. Beta launch: 25 December (trailer, `docs/trailer/SCENARIUSZ.md`, shot 31–32).

This is a planning ticket: the orchestrator splits it into builder tickets in a separate session.

## Context

User decisions 2026-12-08:
- Hosting: the host's own PC exposed through **Cloudflare Tunnel** (no port forwarding). No VPS.
- Accounts: **Supabase Auth**, e-mail + password set by the player. No access codes.
- Sign-up: open form, but **every new account needs the host's approval** before it can join a game.
- Public landing page with the trailer (Cloudflare Pages suggested).

Existing pieces to build on:
- `src/api/seats.py` — seat tokens per player (`_seat_tokens`, `hmac.compare_digest`), host vs seat; the
  account must map onto this layer, not replace it.
- State-mutating routes take `actor: ActorId` (`tests/test_actor_guard.py`).
- `--network` mode in `src/api/__main__.py` (today LAN / ZeroTier).

Open questions for the user (ask before splitting):
- Domain: does the user own one, and is it on Cloudflare DNS? The tunnel and the landing page need it.
- Where the approval happens: a host screen inside the app (recommended) or the Supabase dashboard.
- Landing page content beyond trailer + "Play": rules summary, changelog, Discord link?

Risks to keep in the plan:
- Game graphics are Fantasy Flight Games assets: keep them behind login; the public landing page shows only
  the trailer and text.
- The game runs only while the host's PC is on — state the play hours on the landing page.
- Backend verifies Supabase JWTs server-side (JWKS); never trust a user id sent by the client.
- Restart wipes in-memory state (`saves/` resumes) — the tunnel must not change this contract.

## Steps

1. Orchestrator: confirm the open questions with the user; write the split.
2. Planned tickets (indicative): Cloudflare Tunnel run script + docs; Supabase JWT verification in the API and
   account ↔ seat mapping; host approval list (backend + plain UI); login / sign-up screens (logic first, then
   a designer ticket for the look); landing page with the trailer.

## Done when

- The split tickets exist with their own QA, and this ticket records the links to them.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Writing any code in this ticket.
- Paid hosting, VPS, access codes.
