# Troubleshooting

Start with the two checks that catch most problems:

```bash
opencode-gen-agents --check
python3 -m unittest discover -s tests -t .
```

## The generated agents drift from chains.json

```bash
opencode-gen-agents
```

The generator rewrites every agent file. If the check still fails, confirm it reads the same `chains.json` OpenCode uses.

## An agent is missing from the picker

- OpenCode reads `~/.config/opencode/agents/`. The installer writes there by default.
- `opencode debug agents` lists what OpenCode sees.
- Base rungs are visible. Fallback rungs are hidden and dispatched by ID.

## A dispatch returns 401 or 404

The provider has no credential or the model ID is wrong. Check the provider block in `~/.config/opencode/opencode.json` and the provider's model list. Replace the rung in `chains.json` when the model is not available.

## Every dispatch starts at the last rung

The first model is marked down or failing.

```bash
cat ~/.config/opencode/lib/model-health.json
tail -20 ~/.config/opencode/lib/rung-log.jsonl
```

A model stays down for about ten minutes. Remove it from the chain if it keeps failing.

## A hidden rung cannot be found

Hidden rungs use positional suffixes:

- four rungs: `<role>`, `-2`, `-3`, `-last`
- three rungs: `<role>`, `-2`, `-last`
- two rungs: `<role>`, `-last`
- one rung: `<role>`

A three-rung role has no `-3`. Confirm the file exists before dispatching it.

## The archive does not write or commit

Check the archive directory and run the script directly:

```bash
ls -la ~/.local/share/session-archive/opencode-sessions/
python3 ~/.local/bin/session-archive.py archive-one --no-push <session-id>
```

Common causes: the directory is not writable, the archive is not a git repository, or the secret scan blocked the commit.

## Notifications do not appear

- `notify-send` must be installed.
- `AGENT_NOTIFY` must not be `0`.
- The plugin must be present at `~/.config/opencode/plugins/agent-finished.js`.

## A session is slow or expensive

```bash
python3 ~/.config/opencode/lib/session-budget.py
```

High parent tokens and peak context mean the session is re-reading its own history. Write `HANDOFF.md` and `STATE.md`, then open a new session. Start a new child when a subagent reaches its step cap.

## Permission denied on a tool

The role's permissions in `chains.json` or the generated agent deny that action. Reviewers are read-only on purpose. The tester edits test files only. Change the role prompt and permissions in the generator when a role genuinely needs more access.

## Tests fail after an edit

Run the failing test alone, then the full suite. The suite uses temp health and log paths, so it cannot mark a live model down. A failure in the generator check means the checked-in agents no longer match `chains.json`.
