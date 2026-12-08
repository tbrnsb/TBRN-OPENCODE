# Setup

This guide installs TBRN-OPENCODE into an OpenCode V2 config directory, points the chains at models you can access, and checks the result.

## Requirements

- OpenCode V2. Tested with 2.4.x.
- bash 4 or newer.
- Python 3.10 or newer.
- git.
- `jq` is optional. The installer validates JSON with Python when `jq` is missing.

## Install

```bash
git clone https://github.com/tbrnsb/TBRN-OPENCODE.git
cd TBRN-OPENCODE
./install/install.sh --dry-run
./install/install.sh
```

The installer backs up files it replaces and asks for confirmation. Run `--dry-run` first to list every target. Use `--force` to skip the prompt.

```bash
./install/install.sh --config-dir /path/to/opencode-config
```

A non-default config directory keeps the generated agents separate from your daily config. OpenCode reads `~/.config/opencode` by default. The plugin helper scripts always go to `~/.local/bin` because the plugins spawn them from that path.

## What the installer writes

| Destination | Contents |
|---|---|
| `~/.config/opencode/opencode.json` | Providers, plugins, compaction and tool-output limits |
| `~/.config/opencode/chains.json` | Role rungs, step caps, global fallback chain |
| `~/.config/opencode/AGENTS.md` | Operating rules loaded by every session |
| `~/.config/opencode/agents/*.md` | 55 generated agent files |
| `~/.config/opencode/plugins/*.js` | Session archive and finish notification |
| `~/.config/opencode/lib/` | Health, ladder, logging, secret scan, generator, budget |
| `~/.config/opencode/skills/` | `tbrn` and `stop-slop` |
| `~/.local/bin/` | Archive, notification, and wrapper scripts |

Existing files get a `.bak.<timestamp>` copy before replacement.

## Provider setup

OpenCode stores credentials in its own auth files. Add a provider with OpenCode's auth flow, or define a provider block in `~/.config/opencode/opencode.json`. Do not put keys in this repository.

The shipped `chains.json` uses OpenCode Go models plus free overflow models. Open `~/.config/opencode/chains.json` and replace any model you cannot reach with one your providers expose.

```json
{
  "roles": {
    "coder": {
      "rungs": [
        "your-provider/strong-coder",
        "your-provider/fast-coder"
      ],
      "steps": 180
    }
  },
  "last_resort": [
    "your-provider/fallback-one",
    "your-provider/fallback-two"
  ]
}
```

Rules for a role:

- `rungs` takes one to four model IDs in `provider/model` form.
- The order is the fallback order. Rung one runs first.
- `steps` sets a hard model-step cap for that role. At the cap OpenCode removes tools and asks the agent for a summary.
- Four rungs produce `<role>.md`, `<role>-2.md`, `<role>-3.md`, `<role>-last.md`.
- Three rungs skip `-3`.
- Two rungs produce `<role>.md` and `<role>-last.md`.
- One rung produces only `<role>.md`.
- `last_resort` runs after every rung of a role fails, before the mastermind takes over.

## Regenerate agents

Edit `chains.json`, then run:

```bash
opencode-gen-agents
opencode-gen-agents --check
```

The first command rewrites all agent files. The second fails when the files drift from `chains.json`. Never edit a generated agent by hand. The installer puts the generator at `~/.config/opencode/lib/gen-fallbacks.py`.

## Verify

```bash
opencode-gen-agents --check
python3 -m unittest discover -s tests -t .
opencode debug agents
```

`opencode debug agents` should list the generated agents. The test suite runs offline with temp health and log files.

## Optional: session archive

`plugins/session-archive.js` saves every session to a private git repository under `~/.local/share/session-archive/opencode-sessions/`. The first archive creates a local repository. Add a remote when you want it pushed. It writes one Markdown file per top-level session and one line per subagent dispatch in `DISPATCHES.md`. The archive script redacts secret patterns before writing.

To disable it, delete `~/.config/opencode/plugins/session-archive.js`. To change the repository name or per-project routing, edit the constants at the top of `~/.local/bin/session-archive.py`.

## Optional: finish notifications

`plugins/agent-finished.js` sends a desktop notification when a subagent finishes. It needs `notify-send` on Linux. Set `AGENT_NOTIFY=0` to disable it without removing the plugin. Set `AGENT_NOTIFY_ALL=1` to include top-level sessions.

## Update

```bash
cd TBRN-OPENCODE
git pull
./install/install.sh
```

The installer compares files, backs up anything it replaces, and reruns the drift check.

## Troubleshooting

### An agent is missing

```bash
opencode debug agents
opencode-gen-agents --check
```

Run `opencode-gen-agents` if the check reports drift or missing files. Confirm the config directory is the one OpenCode reads.

### A rung returns 401 or 404

The provider has no credential for that model, or the model ID is wrong. Check your OpenCode provider config and the model list for that provider. Replace the rung in `chains.json` when the model is not available.

### Every dispatch falls through to the last rung

The first rung is failing before it starts. Check `~/.config/opencode/lib/model-health.json` and `~/.config/opencode/lib/rung-log.jsonl` for the model and outcome. A model marked down stays out for about ten minutes.

### The archive does not commit

Check that `~/.local/share/session-archive/opencode-sessions/` is writable and is a git repository. Run the archive script directly with a session ID to see its error:

```bash
python3 ~/.local/bin/session-archive.py archive-one --no-push <session-id>
```

### The ladder fails on a hidden rung

Hidden rungs are dispatched by ID: `coder-2`, `coder-3`, `coder-last`. A role with three rungs has no `-3`. Confirm the file exists under `~/.config/opencode/agents/`.

### A session grows too large

Run the budget helper:

```bash
python3 ~/.config/opencode/lib/session-budget.py
```

It prints the session age, assistant turns, parent tokens, and peak context. At the configured budget, write `HANDOFF.md` and `STATE.md`, then open a new session.

## Remove

Files the installer created are listed in the table above. Restore the `.bak.<timestamp>` copies or delete the generated files. Keep your own provider credentials and project state.

## License

MIT. See [LICENSE](LICENSE).
