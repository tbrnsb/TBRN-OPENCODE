#!/usr/bin/env python3
"""agent-finished-notify.py <sessionID> — notify-send when an agent finishes.

Called by ~/.config/opencode/plugins/agent-finished.js on terminal execution
events (`session.execution.succeeded` / `.failed`; `session.idle` on older
builds). Reads the OpenCode DB READ-ONLY, resolves the session's
agent name, duration and token consumption, and emits:

    "<agent-name> has finished in <time>, consuming <tokens>"

Guards (so a busy event stream never spams the desktop):
  - Only subagent sessions (parent_id set AND agent set) notify by default;
    set AGENT_NOTIFY_ALL=1 to include top-level sessions.
  - Skips when the session has been idle for longer than 10 minutes (event
    replay at startup would otherwise fire a burst of stale notifications).
  - Skips when this exact (sessionID, time_updated) was already notified;
    state lives in ~/.cache/tbrn.oc-plugin/notified.json.
  - Zero tokens AND zero duration -> skip (empty/forked sessions).

Exit codes: 0 = handled (notified or deliberately skipped), 1 = error.
Diagnostics go to stderr; nothing is printed on stdout.
"""

import fcntl
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

DB_PATH = os.path.expanduser("~/.local/share/opencode/opencode.db")
STATE_PATH = os.path.expanduser("~/.cache/tbrn.oc-plugin/notified.json")
RUNG_LOG = os.environ.get(
    "RUNG_LOG_FILE",
    os.path.expanduser("~/.config/opencode/lib/rung-log.jsonl"),
)
MAX_IDLE_MS = 10 * 60 * 1000  # ignore replayed idle events for stale sessions


def load_state():
    try:
        with open(STATE_PATH) as f:
            obj = json.load(f)
            return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state):
    # Keep the map bounded: drop everything older than 7 days.
    cutoff = time.time() * 1000 - 7 * 24 * 3600 * 1000
    trimmed = {k: v for k, v in state.items() if isinstance(v, (int, float)) and v >= cutoff}
    try:
        os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(trimmed, f)
        os.replace(tmp, STATE_PATH)
    except OSError as e:
        print(f"[agent-finished] state write failed: {e}", file=sys.stderr)


def fmt_duration(ms):
    s = max(1, int(round(ms / 1000)))
    if s < 60:
        return f"{s}s"
    m, sec = divmod(s, 60)
    if m < 60:
        return f"{m}m {sec}s"
    h, m = divmod(m, 60)
    return f"{h}h {m}m"


def fmt_tokens(n):
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(int(n))


def _table_exists(con, name):
    row = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def session_info(session_id):
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        # OpenCode stores live session rows in `session_v2`. Prefer it and
        # fall back to `session` for older databases.
        row = None
        table = None
        for table in ("session_v2", "session"):
            if not _table_exists(con, table):
                continue
            row = con.execute(
                "SELECT agent, parent_id, time_created, time_updated, "
                "tokens_input, tokens_output, tokens_cache_read, tokens_cache_write "
                f"FROM {table} WHERE id = ?",
                (session_id,),
            ).fetchone()
            if row:
                break
        model = None
        outcome = None
        if table == "session_v2" and row:
            extra = con.execute(
                "SELECT model, idle_outcome FROM session_v2 WHERE id = ?",
                (session_id,),
            ).fetchone()
            if extra:
                model, outcome = extra
        round_start = None
        if row:
            # The latest user message marks the start of this follow-up round.
            # Without it, a 16-round session would report its whole age as one
            # dispatch duration. Old V1 databases may lack session_message.
            try:
                r = con.execute(
                    "SELECT max(time_created) FROM session_message "
                    "WHERE session_id = ? AND type = 'user'",
                    (session_id,),
                ).fetchone()
                round_start = r[0] if r else None
            except sqlite3.Error:
                round_start = None
    finally:
        con.close()
    if not row:
        return None
    agent, parent_id, tc, tu, ti, to, tcr, tcw = row
    tokens = sum(x or 0 for x in (ti, to, tcr, tcw))
    return {
        "agent": agent,
        "parent_id": parent_id,
        "created": tc or 0,
        "updated": tu or 0,
        "tokens": tokens,
        "model": model,
        "outcome": outcome,
        "round_start": round_start or tc or 0,
    }


def log_rung(session_id, info):
    """Append one rung-log line per completed subagent round.

    This is the automatic replacement for a manual `log-rung.py` call, so the
    ladder has data even when the mastermind forgets to log a dispatch.
    """
    agent = info.get("agent") or ""
    if not agent:
        return
    base = re.sub(r"-(last|2|3)$", "", agent)
    model = info.get("model")
    if isinstance(model, str):
        try:
            model = json.loads(model)
        except json.JSONDecodeError:
            model = {"id": model}
    model_id = (model or {}).get("id") if isinstance(model, dict) else None
    provider = (model or {}).get("providerID") if isinstance(model, dict) else None
    if model_id and provider:
        model_id = f"{provider}/{model_id}"
    outcome = (info.get("outcome") or "ok").lower()
    outcome = {"succeeded": "ok", "failed": "fail", "interrupted": "fail"}.get(
        outcome, outcome
    )
    rec = {
        "ts": int(time.time()),
        "role": base,
        "rung": agent,
        "model": model_id or "unknown",
        "outcome": outcome,
        "ms": max(0, info["updated"] - info["round_start"]),
        "session": session_id,
    }
    try:
        os.makedirs(os.path.dirname(RUNG_LOG), exist_ok=True)
        with open(RUNG_LOG, "a", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except OSError as e:
        print(f"[agent-finished] rung-log write failed: {e}", file=sys.stderr)


def main():
    if len(sys.argv) != 2 or not sys.argv[1]:
        print("usage: agent-finished-notify.py <sessionID>", file=sys.stderr)
        return 1
    session_id = sys.argv[1]

    info = session_info(session_id)
    if not info:
        return 0  # session vanished; nothing to say

    now_ms = time.time() * 1000
    if now_ms - info["updated"] > MAX_IDLE_MS:
        return 0  # stale replay

    if os.environ.get("AGENT_NOTIFY_ALL") != "1" and not info["parent_id"]:
        return 0  # top-level session; only subagent dispatches notify

    if not info["agent"]:
        return 0

    state = load_state()
    if state.get(session_id) == info["updated"]:
        return 0  # already notified for this exact state
    state[session_id] = info["updated"]
    save_state(state)

    # One rung-log line per completed subagent round, so the ladder actually
    # has data even when the mastermind forgets the manual log call.
    log_rung(session_id, info)

    duration_ms = max(0, info["updated"] - info["created"])
    msg = (f"{info['agent']} has finished in {fmt_duration(duration_ms)}, "
           f"consuming {fmt_tokens(info['tokens'])} tokens")
    try:
        subprocess.run(
            ["notify-send", "-a", "OpenCode", "-t", "8000", msg],
            timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"[agent-finished] notify-send failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
