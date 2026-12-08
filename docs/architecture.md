# Architecture

TBRN-OPENCODE turns a set of Markdown agent files into a workflow: one primary agent plans and dispatches, specialist subagents do the work, reviewers check it, and the archiver commits it.

## From chains to agents

`chains.json` is the source of truth. It lists the rungs for each role and an optional step cap.

```json
"coder": {
  "rungs": ["provider/model-a", "provider/model-b"],
  "steps": 180
}
```

`scripts/gen-fallbacks.py` reads that file and writes one Markdown agent per rung:

| Rungs | Files |
|---:|---|
| 4 | `<role>.md`, `<role>-2.md`, `<role>-3.md`, `<role>-last.md` |
| 3 | `<role>.md`, `<role>-2.md`, `<role>-last.md` |
| 2 | `<role>.md`, `<role>-last.md` |
| 1 | `<role>.md` |

Base rungs stay visible. Fallback rungs carry `hidden: true` and are dispatched by ID after the previous rung fails. Mastermind fallbacks stay visible because mastermind is a primary agent and OpenCode switches primary agents with Tab.

Every agent gets a description, a color, a model, permissions, and the role prompt. A capped role also gets a `STEP BUDGET` paragraph: write `CHECKPOINT.md` before the limit, then let a fresh session continue.

The generated files are disposable. Edit `chains.json` and rerun the generator. Never hand-edit an agent file.

## Dispatch flow

1. `mastermind` reads the request and inspects the repository.
2. It writes the plan, or dispatches `planner` when the job needs one.
3. It dispatches one subagent through the `subagent` tool. The mastermind's permissions list the roles it may launch. Everything else is denied.
4. The child runs with fresh context. When it goes idle, the parent receives a report.
5. The mastermind updates `.orchestrator/STATE.md`, then dispatches the next role.

One child at a time is deliberate. Free tiers rate-limit, parallel branches conflict, and a serial workflow stays easy to audit.

## Failure ladder

A failed rung counts as a 429, timeout, empty reply, 5xx, or unusable output.

1. Retry the same model once.
2. Mark it down for about ten minutes in `lib/model-health.json`.
3. Dispatch the next rung by ID.
4. After the role's rungs, try the global `last_resort` chain from `chains.json`.
5. If that fails too, the mastermind takes over the role.

The health registry lives in `~/.config/opencode/lib/model-health.json`. The dispatch log lives in `~/.config/opencode/lib/rung-log.jsonl`. A failed chain can be recorded with `lib/log-agent-issue.py`.

## Critic and reviewer independence

`critic` and `code-reviewer` must differ by model family from every model that edited the diff. `author_models` in `.orchestrator/STATE.md` records those models. The family map lives in `chains.json`.

`security-reviewer` and `final-verifier` are exempt. They check commands, tests, and secret scans rather than judging the author's code.

`ladder.py --pick-critic <state-file>` prints the first critic rung whose family differs from every author model. It fails when `author_models` is missing.

## Verification gates

A job finishes when the evidence exists:

- `tester` reruns the acceptance commands and reports pass or fail.
- `critic` scores the work out of ten. Below nine means another round.
- `code-reviewer` and `security-reviewer` review the actual diff.
- `final-verifier` reruns the acceptance commands against the original request.
- A critic score alone never finishes the job. Tests, static analysis, and a clean diff review are required too.

Caps: three debug loops per issue, three critic rounds, then escalate.

## State

Each project keeps its own state:

```
<project>/.orchestrator/STATE.md
```

The file records the current task, decisions, files changed, dispatches, and `author_models`. Keep it project-local. A shared file under `$HOME` lets two sessions overwrite each other.

`HANDOFF.md` records what the next session needs when the current one stops.

## Plugins

| Plugin | Behavior |
|---|---|
| `session-archive.js` | On a terminal execution event, spawns `lib/session-archive.py`. The script writes a Markdown transcript, a dispatch line for subagents, and commits. |
| `agent-finished.js` | On a terminal event, spawns `lib/agent-finished-notify.py`. The script sends a desktop notification and appends a rung-log line. |

Both plugins are thin adapters. The Python scripts hold the logic, read the OpenCode database read-only, and never throw into the server event loop.

## File layout

```
config/live/
  AGENTS.md          operating rules for every session
  chains.json        role rungs and caps
  opencode.json      providers, plugins, compaction
  agents/            generated agent files
lib/                 health, ladder helpers, archive, notify, budget
plugins/             OpenCode V2 plugins
scripts/             generator and ladder
skills/              tbrn, stop-slop
tests/               offline tests
```
