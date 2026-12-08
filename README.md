# TBRN-OPENCODE

Multi-agent orchestration for OpenCode V2.

One primary agent sizes each job, writes a plan, and hands the work to specialist subagents. Every role has a model fallback ladder. A rate-limited or broken model cools down for ten minutes and the next rung takes over. Independent reviewers check the result before the work is called done.

Tested with OpenCode 2.4.x.

## Quick start

Requirements: OpenCode V2, bash, Python 3.10+, git. `jq` is optional.

```bash
git clone https://github.com/tbrnsb/TBRN-OPENCODE.git
cd TBRN-OPENCODE
./install/install.sh --dry-run   # preview every change
./install/install.sh             # install
```

The installer backs up files it replaces, installs the agents, plugins, helpers, and skills, then runs a drift check. Start OpenCode and press Tab to select `mastermind`.

## What you get

- **15 roles, 55 agent files.** Ten roles have four rungs, five roles have three.
- **Model ladders.** A failed rung retries once, marks the model down for ten minutes, then moves on. When a role runs out of rungs, a global fallback chain runs before the mastermind takes over.
- **Independent verification.** The tester reruns every command. The critic scores the work on correctness, maintainability, consistency, and security. A score below 9/10 sends it back. The final verifier runs the acceptance commands itself.
- **Project-local state.** Each project keeps its own `.orchestrator/STATE.md`. No shared global state file.
- **Hard step budgets.** A subagent that reaches its cap writes a checkpoint and stops. The mastermind continues in a fresh session instead of growing one huge context.
- **Archive and notification plugins.** A plugin saves every session to a private git repo and notifies you when a subagent finishes. Both are plain local scripts. Remove them if you do not want them.
- **Skills.** `tbrn` for the workflow and `stop-slop` for prose, both installed with the config.

## How a job runs

1. `mastermind` reads the request, inspects the repository, and decides which roles the job needs.
2. `planner` writes `PLAN.md` with ordered tasks, files, acceptance criteria, and risks.
3. `mastermind` dispatches one subagent at a time. Parallel dispatch stays off: free tiers rate-limit, and one job per branch stays easy to review.
4. A failure moves down the role's ladder. Success returns a report to the mastermind, which updates `.orchestrator/STATE.md`.
5. `tester`, `critic`, `final-verifier`, and the focused reviewers check the result. A critic score alone never finishes the job.
6. `archiver` stages the commit, scans the diff for secrets, writes the session log, and commits. It never force-pushes.

## Roles

| Agent | Job | Writes |
|---|---|---|
| `mastermind` (M.A.X.I.M.) | Sizes the job, plans, dispatches, tracks state | State and handoff files |
| `planner` (S.T.R.A.T.E.G.I.S.T.) | Ordered plan with acceptance criteria | `PLAN.md` |
| `coder` (C.I.P.H.E.R.) | Implements one task at a time | Source and test files |
| `tester` (V.A.L.I.D.A.T.O.R.) | Reruns tests, build, and static analysis | Test files only |
| `debugger` (P.A.T.C.H.) | Finds the root cause before fixing | Source files |
| `critic` (J.U.D.G.E.) | Scores correctness, maintainability, consistency, security | Nothing |
| `designer` (S.T.Y.L.I.S.T.) | UI/UX spec and implemented-UI review | Design specs |
| `copywriter` (I.N.K.) | README, changelog, in-app strings | Text files only |
| `explorer` (S.C.O.U.T.) | Maps the repo, files, dependencies, constraints | Nothing |
| `code-reviewer` (G.U.A.R.D.) | Reviews the actual diff for regressions and architecture breaks | Nothing |
| `archiver` (L.O.G.) | Commits, secret scan, session log, PRs | Git and log files |
| `security-reviewer` | Audits the diff for secrets, injection, unsafe IO, auth gaps | Nothing |
| `final-verifier` | Reruns acceptance commands against the original request | Nothing |
| `ui-reviewer` | Checks screenshots and the implemented UI against the spec | Nothing |
| `general` | Multi-step work that fits no other role | Per task |

## Configure models

The shipped chains use OpenCode Go with free overflow models. If you use another provider, edit `config/live/chains.json` before or after install.

```json
{
  "roles": {
    "coder": {
      "rungs": ["your-provider/strong-coder", "your-provider/fast-coder"],
      "steps": 180
    }
  }
}
```

Each role takes one to four rungs. `steps` is a hard model-step cap for that role. The generator copies `chains.json` into agent frontmatter.

```bash
opencode-gen-agents           # regenerate after editing chains.json
opencode-gen-agents --check   # fail if agents drift from chains.json
```

Provider credentials belong in OpenCode's own auth and provider config. This repository never stores keys.

## Verify

```bash
opencode-gen-agents --check
python3 -m unittest discover -s tests -t .
```

The installer runs the generator check and a ladder dry-run after it writes files.

## Files

```
config/live/        agents, chains, AGENTS.md, opencode.json
install/            installer
lib/                health, ladder helpers, archive, notifications, budget
plugins/            OpenCode V2 plugins
scripts/            generator and ladder
skills/             tbrn and stop-slop
tests/              offline tests
docs/               architecture, operations, troubleshooting
```

## Docs

- [SETUP.md](SETUP.md): install, provider setup, customization, troubleshooting.
- [docs/architecture.md](docs/architecture.md): roles, dispatch flow, ladders, state.
- [docs/operations.md](docs/operations.md): state files, budgets, archive, notifications, logs.
- [docs/troubleshooting.md](docs/troubleshooting.md): common failures and checks.

## Limits

- One subagent runs at a time by design.
- Model quality and rate limits decide how well the ladders work. Change the chains to match the providers you can use.
- The archive plugin writes to a private git repository under `~/.local/share/session-archive/`. Remove `plugins/session-archive.js` if you do not want that.
- Desktop notifications need `notify-send` on Linux. Remove `plugins/agent-finished.js` if you do not want them.

## License

MIT. See [LICENSE](LICENSE). The bundled `stop-slop` skill is MIT and keeps its own attribution.

---

P.S. The capitals in the roles table are backronyms. M.A.X.I.M. is Master Agent for Xecutive Intelligence & Management; S.T.R.A.T.E.G.I.S.T. is Systematic Task Roadmap & Action Tactician for Execution, Goals, Insights, & Sequenced Tracking; C.I.P.H.E.R. is Code Implementation & Programming Hierarchy Engine for Runtime; V.A.L.I.D.A.T.O.R. is Verification & Automated Logic Inspection Device for Accuracy & Test Output Review; P.A.T.C.H. is Programmatic Analyzer for Troubleshooting & Code Healing; J.U.D.G.E. is Justified Unit & Design Guardian Evaluator; S.T.Y.L.I.S.T. is Surface Token & You-Centered Layout Interface System Transformer; I.N.K. is Information, Narrative, & Knowledge-Crafter; S.C.O.U.T. is Search, Context, Overview, & Unstructured Terrain-Gatherer; G.U.A.R.D. is Git-level Unit & Architecture Refinement Directive; L.O.G. is Local Output & Global-Memory Saver.
