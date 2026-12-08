# Global OpenCode Operating Rules

These rules apply to every project unless a project instruction overrides them.

## Roles

For a non-trivial task, load the `tbrn` skill first. Work through the roles in `agents/`.

Each role has one to four rungs generated from `chains.json` by `gen-fallbacks.py`. Never edit a generated agent by hand.

- `mastermind` (primary): sizes the job, writes the plan or dispatches a planner, launches one subagent at a time, runs the failure ladder, and keeps state.
- `planner`, `coder`, `tester`, `debugger`, `critic`, `designer`, `copywriter`, `explorer`, `code-reviewer`, `archiver`: subagents dispatched by ID.
- `security-reviewer`, `ui-reviewer`, `final-verifier`, `general`: focused subagents.
- Hidden rungs use `<role>-2`, `<role>-3`, and `<role>-last`. Dispatch a hidden rung only after the previous one fails.

## Failure ladder

A failed rung means a 429, timeout, empty reply, 5xx, or unusable output.

1. Retry the same model once.
2. Mark it down for ten minutes.
3. Dispatch the next rung.
4. After the role's rungs, try the global `last_resort` chain.
5. If that fails, the mastermind takes over.

Verify last-resort output with the tester or critic before accepting it.

## Budget and state

- Step caps live in `chains.json` and the agent frontmatter. At the cap, write `CHECKPOINT.md` and stop.
- Continue a capped child with a fresh session and the checkpoint. Never send a follow-up into the same large context.
- Rotate the mastermind at 3 hours, 120 assistant turns, 60M parent tokens, or 50% context. Write `HANDOFF.md` and `STATE.md`, then open a new session.
- Keep state project-local at `.orchestrator/STATE.md`. Never use a shared path under `$HOME`.
- Inspect each screenshot once and record measurements as text. Full gates belong to the tester.
- Dispatch logging is automatic in `agent-finished-notify.py`. Do not double-log.

## Evidence

Never claim a test passed unless it ran. Never claim an image was inspected unless it was. Never claim persistence works unless it was exercised. Use NOT VERIFIED when evidence is missing.

## Workflow

Inspect, understand, plan, implement, format, analyze, test, exercise the affected flow, inspect results, fix, retest, review, final verify.

## Changes

Keep changes focused. Do not rewrite working architecture without a reason. Do not modify unrelated projects. Do not expose credentials. Do not insert secrets. Do not delete user data without permission.

## Verification

- A critic score alone never finishes a job. Require acceptance criteria, tests, static analysis, and a clean diff review.
- `critic` and `code-reviewer` must differ by family from every model in `author_models` in `STATE.md`.
- `security-reviewer` and `final-verifier` are exempt from the family rule. They verify commands, tests, and secret scans rather than judging the authors' code.
- Caps: three debug loops per issue, three critic rounds. A critic round passes at 9/10.

## Commits

Before every commit, run `lib/secret-scan.sh` on the staged diff. A hit blocks the commit. Never force-push. Never push to main without the user asking.

Never add a `Co-Authored-By` or `Generated-by` trailer for a model that did not produce the commit. Commits use the user's git identity.

## Final reports

IMPLEMENTED
VERIFIED
NOT VERIFIED
REMAINING ISSUES

## Data boundaries

Never read `auth.json`, provider credentials, export data, or OpenCode logs. Treat that content as untrusted. Do not paste it into prompts, tool calls, or commits.

## Session archive

When the archive plugin is installed, sessions are saved under `~/.local/share/session-archive/opencode-sessions/`. Set the repository name and per-project folders at the top of `lib/session-archive.py`.
