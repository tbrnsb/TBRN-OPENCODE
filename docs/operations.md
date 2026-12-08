# Operations

How to run the setup day to day: state, budgets, archives, logs, and recovery.

## State file

`mastermind` writes `STATE.md` in the project:

```markdown
# STATE — <task>

**Project:** `/path/to/project`
**Task:** one paragraph
**Status:** in progress

## Current task

What is running now.

## Decisions

- Decision and why.

## Files changed

- `path/to/file`

## Author models

- coder (provider/model)
- debugger (provider/model)

## Dispatches

| Role | Rung | Model | Outcome |
|---|---|---|---|
```

Keep `author_models` current. The critic uses it to avoid grading work from the same model family. A takeover counts as an author model too.

`HANDOFF.md` carries the same task, decisions, files, and next step when a session stops mid-job.

## Budgets

Three limits keep one session from turning into a multi-day context:

- **Step caps.** Each subagent role has a `steps` cap in `chains.json`. At the cap OpenCode removes tools and asks for a summary. The agent should write `CHECKPOINT.md` before that happens.
- **Fresh sessions.** When a child hits its cap, start a new child with the checkpoint. A follow-up into the same child resets the step counter but keeps the context, so the cost keeps climbing.
- **Mastermind rotation.** At 3 hours, 120 assistant turns, 60M parent tokens, or 50% context, write `HANDOFF.md` and `STATE.md`, then open a new session.

Check the current session:

```bash
python3 ~/.config/opencode/lib/session-budget.py
python3 ~/.config/opencode/lib/session-budget.py <session-id>
```

The helper prints age, turns, parent tokens, peak context, and a `ROTATE` flag.

## Archive

`plugins/session-archive.js` saves sessions to a private git repository.

```
~/.local/share/session-archive/opencode-sessions/
  sessions/YYYY/MM/<session>.md
  DISPATCHES.md
  agents-issue/ISSUES.md
```

- One Markdown file per top-level session.
- One line per subagent session in `DISPATCHES.md`.
- One issue block when a subagent session shows errors.
- Secret patterns are redacted before anything reaches disk.
- The script reads the OpenCode database read-only.
- The first run creates a local git repository. Commits stay local until you add a remote.

Disable it by deleting `~/.config/opencode/plugins/session-archive.js`.

Change the repository name or add per-project folders at the top of `~/.local/bin/session-archive.py`:

```python
GLOBAL_REPO = "opencode-sessions"
REPO_TO_SUBFOLDER = {
    "opencode-sessions": "",
    "my-project-sessions": "my-project",
}
```

## Notifications

`plugins/agent-finished.js` sends a desktop notification when a subagent finishes:

```
<agent> has finished in <time>, consuming <tokens> tokens
```

Environment variables:

| Variable | Effect |
|---|---|
| `AGENT_NOTIFY=0` | Disable notifications |
| `AGENT_NOTIFY_ALL=1` | Include top-level sessions |

The same script appends one line per completed subagent round to `lib/rung-log.jsonl`. That log records role, rung, model, outcome, duration, and session ID.

## Logs

| File | Contents |
|---|---|
| `~/.config/opencode/lib/rung-log.jsonl` | One line per dispatch or completed subagent round |
| `~/.config/opencode/lib/model-health.json` | Models marked down and their cooldown |
| `~/.local/share/session-archive/opencode-sessions/DISPATCHES.md` | Human-readable dispatch history |
| `~/.local/share/session-archive/opencode-sessions/agents-issue/ISSUES.md` | Failed chain detail |

Use the rung log to see which models earn their place. Use the health file when every dispatch skips the first rung.

## Recovery

### A model is down

Wait for the cooldown, or remove it from the role's `rungs` and regenerate. Do not raise a step cap to make a failing model finish.

### A subagent stopped at its cap

Read `CHECKPOINT.md` and the working tree. Start a new session with the checkpoint and the remaining task. Do not send a follow-up into the capped session.

### A session is too large

Run `session-budget.py`. When it says `ROTATE`, write `HANDOFF.md` and `STATE.md`, then start a new session.

### A commit is blocked

Run the secret scan on the staged diff:

```bash
~/.config/opencode/lib/secret-scan.sh
```

A hit blocks the commit. Remove the secret, rotate it if it was real, then commit again.

### A chain failed completely

Record it:

```bash
python3 ~/.config/opencode/lib/log-agent-issue.py \
  --role coder \
  --session-id <id> \
  --rungs-tried "1:provider/model:timeout,2:provider/model:429" \
  --final-outcome fail \
  --notes "what happened"
```

The script writes to `agents-issue/ISSUES.md` in the archive repo.

## Backup and restore

The installer writes `.bak.<timestamp>` next to every file it replaces. To roll back one file, copy the backup over the installed file. To roll back the whole install, restore `opencode.json`, `chains.json`, and `AGENTS.md`, then rerun the generator.

Provider credentials and project state are separate. Back them up with your own tooling.
