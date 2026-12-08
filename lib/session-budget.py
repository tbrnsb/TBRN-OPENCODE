#!/usr/bin/env python3
"""Print the live session budget in one line.

    session-budget.py [session-id]

Uses $OPENCODE_SESSION_ID when no id is given. Read-only. Flags ROTATE when the
session crosses the AGENTS.md rotation budget: 3h wall, 120 assistant turns,
60M parent tokens or 500k peak context.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import sys

DB = os.path.expanduser("~/.local/share/opencode/opencode.db")
WALL_H = 3.0
TURNS = 120
PARENT_M = 60.0
PEAK_K = 500.0


def main() -> int:
    sid = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("OPENCODE_SESSION_ID")
    if not sid:
        print("usage: session-budget.py <session-id>  (or set OPENCODE_SESSION_ID)")
        return 2
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    row = con.execute(
        "SELECT title, time_created, time_updated, time_suspended,"
        " tokens_input+tokens_output+tokens_reasoning+tokens_cache_read"
        " FROM session_v2 WHERE id=?",
        (sid,),
    ).fetchone()
    if not row:
        print(f"unknown session {sid}")
        return 2
    title, created, updated, suspended, total = row
    turns = con.execute(
        "SELECT count(*) FROM session_message WHERE session_id=? AND type='assistant'",
        (sid,),
    ).fetchone()[0]
    peak = 0
    for (data,) in con.execute(
        "SELECT data FROM session_message WHERE session_id=? AND type='assistant'",
        (sid,),
    ):
        try:
            tok = (json.loads(data) or {}).get("tokens") or {}
        except json.JSONDecodeError:
            continue
        peak = max(peak, tok.get("input", 0) + (tok.get("cache") or {}).get("read", 0))
    con.close()

    end = updated or created
    hours = (end - created) / 3.6e6
    flags = []
    if hours >= WALL_H:
        flags.append(f"wall {hours:.1f}h")
    if turns >= TURNS:
        flags.append(f"turns {turns}")
    if total and total / 1e6 >= PARENT_M:
        flags.append(f"parent {total / 1e6:.0f}M")
    if peak / 1000 >= PEAK_K:
        flags.append(f"ctx {peak / 1000:.0f}k")
    state = "ROTATE" if flags else "ok"
    stamp = dt.datetime.fromtimestamp(end / 1000).strftime("%Y-%m-%d %H:%M")
    print(
        f"{state}  {sid}  {hours:.1f}h  {turns} turns  "
        f"{total / 1e6:.1f}M parent  peak {peak / 1000:.0f}k  "
        f"{'suspended ' if suspended else ''}last {stamp}  {title or ''}"
        + (f"  [{', '.join(flags)}]" if flags else "")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
