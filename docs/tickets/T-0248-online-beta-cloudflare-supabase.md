---
id: T-0248
title: Online beta without ZeroTier — Cloudflare Tunnel, Supabase accounts approved by the host
status: done
owner: orchestrator
scope: mixed
created: 2026-12-08
---

## Goal

Players join a game from an ordinary web address in their browser — no ZeroTier, no software to install.
Everyone signs up with an e-mail and a password; a new account can play only after the host approves it.
After logging in a player lands back on their own seat. A public landing page shows the trailer and a
"Play" button. Beta launch: **no fixed date** (user decision 2026-12-21: the 25 December date is dropped; the beta
comes after the user's full playtest, gate row F). Trailer: `docs/trailer/SCENARIUSZ.md`, shot 31–32.

User decisions 2026-12-21 (re-planning in progress, director grilling): a polished in-app login screen matters
more than speed; the user owns **no domain**; everything must be **free**. The Cloudflare Tunnel + Supabase
choice below is under review.
- Accounts: **invite links instead of Supabase** (user decision 2026-12-21). The host generates a link, the player
  sets a nick + password on our own login screen; holding the host's link is the approval. Password reset = host
  action. No e-mail, no third-party auth.
- Landing page: static, on free static hosting (e.g. Cloudflare Pages `*.pages.dev`), so it stays up while the
  host's PC is off; only the game itself needs the PC. Trailer embedded from a video host (static hosts cap the
  file size).
- Every player has a **persistent account** (created through the invite link, nick + password), not tied to one
  seat or one game. After login the player lands in a **lobby**; the seat is picked there per game
  (user decision 2026-12-21).
- A disconnected player's seat is **taken over by a bot**; on reconnect the seat is handed back **at once**
  (user decision 2026-12-21).
- **Any** logged-in player may create a game in the lobby and invite others (user decision 2026-12-21).
- Lobby has: game list (join / resume), players online, chat, history of finished games (user decision
  2026-12-21).
- Hosting must stay portable: the same app runs on the host's PC (tunnel) or later on a VPS with no code change
  (director proposal 2026-12-21, user question "can it run without my PC").
- Open: tunnel = Tailscale Funnel (free stable `*.ts.net`) vs own domain (~11 USD/yr `.com` at Cloudflare
  Registrar) + named Cloudflare Tunnel.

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

## Result

Split by the director 2026-12-21 after a grilling session with the user (the Cloudflare Tunnel + Supabase choice
above is superseded). Spec: `docs/plans/online-beta.md`. Tickets: T-0831 (public mode, loopback is not host),
T-0832 (accounts + invites backend), T-0833 (core globals per table), T-0834 (table registry), T-0835 (lobby API),
T-0836 (frontend plumbing), T-0837 (login / invite / lobby screens logic), T-0838 (their look, designer), T-0839
(admin screens), T-0840 (bot covers a disconnected seat), T-0841 (finished-games history), T-0842 (Funnel hosting
script + wizard), T-0843 (static landing page, designer), T-0844 (end-to-end flow). Order and lanes:
`docs/tickets/QUEUE.md` Block 98 notes.
