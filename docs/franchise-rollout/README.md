# Franchise rollout: agent handoff pack

These files hold everything an agent needs to carry out one phase of the
FinERP multi-franchise rollout, with no earlier conversation. Run each phase
as its own agent session.

Snapshot date: 2026-10-11. Facts were checked on the live systems on
2026-10-10. Check them again before any destructive step.

## Files

| File | What it is |
|---|---|
| `00-context.md` | Shared context: goal, final decisions, old world, new world, safety rules, gotchas. **Every agent reads it.** |
| `STATUS.md` | Phase checklist, non-secret outputs that later phases need, and open issues. **Every agent updates it.** |
| `phase-0-prep.md` | Clean up the old server, buy the domain, take a safety dump |
| `phase-1-code.md` | Code changes: branding settings, CORS, Docker, ops scripts, frontend |
| `phase-1b-release.md` | Release the Phase 1 code to the current (old) servers |
| `phase-2-singapore-server.md` | Build the Singapore server and move dev onto it as a rehearsal |
| `phase-3-main-cutover.md` | Move live data and the live backend to Singapore |
| `phase-4-pages-and-domain.md` | Frontend on Cloudflare Pages and the new domain; retire Vercel |
| `phase-5-first-franchise.md` | Bring up the first franchise |
| `phase-6-backups-and-cleanup.md` | Automated backups and removal of the old world |

## Order and dependencies

```
Phase 0 (owner) ──────────────┐
Phase 1 (code) ─> Phase 1b ───┴─> Phase 2 ─> Phase 3 ─> Phase 4 ─> Phase 5
                                                 └──────────────> Phase 6
```

- Phase 0 and Phase 1 can run at the same time.
- Phase 1 can be split across parallel agents: part A (backend), part B
  (frontend) and part C (ops). The API contract between A and B is fixed in
  `phase-1-code.md`.
- Backups (Phase 6, part A) can start any time after Phase 3. Earlier is
  safer, because Neon holds the only live copy of the data.

| Phase | Who | Runs where |
|---|---|---|
| 0 | owner (an agent can guide) | old server, Neon and Cloudflare dashboards |
| 1 | agent(s) | this repo, on the local machine |
| 1b | owner + agent | old server |
| 2 | owner + agent | AWS console + new server |
| 3 | owner + agent | old + new server, Cloudflare DNS |
| 4 | owner + agent | Cloudflare dashboard, new server |
| 5 | owner + agent | new server, Neon, Cloudflare |
| 6 | owner + agent | repo, new server, AWS/Neon/Cloudflare/Vercel |

## Kick-off prompt

Paste this into a fresh Claude Code session in this repo, replacing `N`:

```
You are executing Phase N of the FinERP franchise rollout.
Before doing anything, read these files completely:
  docs/franchise-rollout/README.md
  docs/franchise-rollout/00-context.md
  docs/franchise-rollout/STATUS.md
  docs/franchise-rollout/phase-N-*.md
Check the phase prerequisites against STATUS.md. If any are not done, stop
and tell me which ones.
Follow the phase file. Ask me before every step marked [CONFIRM]. Hand me
every step marked [USER] with the exact thing to click or run.
Never put secrets in chat, in the repo or in STATUS.md.
When you finish, update STATUS.md and give me a short report with the
verification evidence.
```

## When Phase 1 differs from these files

The commands in phases 2-6 assume the recommended ops design in
`phase-1-code.md`, part C: one compose project per slug, a `.deploy` file per
slug, and `ops/release.sh`. If `STATUS.md` lists deviations from Phase 1,
follow the usage headers of the real scripts in `ops/` instead of the literal
commands.

## Markers used in the phase files

- **[USER]**: needs the owner's hands. Examples: console clicks, browser
  logins, typing a password, or a command the session's safety checks block.
  The owner can run a command inside the session by typing `! <command>`.
- **[CONFIRM]**: ask the owner before doing it. This covers production data,
  live DNS, deletions, pushes and merges.
