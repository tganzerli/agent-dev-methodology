#!/usr/bin/env python3
"""Measure how Claude Code sessions spend tokens: delegation and context size.

Reads the local transcripts (~/.claude/projects/<project>/*.jsonl and each session's
subagents/). Prints counts and percentages only, never message content or file names.

Usage:
  sessions.py [--root DIR] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--cap N] [--json]
  sessions.py --all-projects --since 2026-10-22

Cost is in RELATIVE units (input token = 1, cache read = 0.1, cache write = 1.25 for the
5-minute cache and 2 for the 1-hour one, output = 5). It ignores price differences between
models, so it compares shapes and periods; it is not a bill.

`--cap N` reports what cache reads would be if no request carried more than N tokens of
cached context: a ceiling on the saving, because it ignores re-reading files afterwards.

The transcript format is internal to Claude Code and may change. Exits 1 when it finds no
usage to measure, so an empty result is never read as "all good".
"""
import argparse
import collections
import glob
import json
import os
import re
import statistics
import sys

EXEC = re.compile(r"work/executions/(\d{4}-\d\d-\d\d_[\w-]+)\.md")
WRITES = re.compile(r"<<|sed -i|write_text")


def messages(path):
    """Yield (timestamp, message) of assistant records. One reply spans several records."""
    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict) or rec.get("type") != "assistant":
                continue
            msg = rec.get("message")
            if isinstance(msg, dict):
                yield str(rec.get("timestamp") or ""), msg


def usage_of(msg):
    """The numeric fields of a message's usage, with the 1-hour cache write flattened in."""
    u = msg.get("usage")
    if not isinstance(u, dict):
        return {}
    detail = u.get("cache_creation")
    flat = {**u, **(detail if isinstance(detail, dict) else {})}
    return {k: v for k, v in flat.items() if type(v) in (int, float)}


def written_executions(msg):
    """Executions a tool call writes. Exact for Write/Edit (the target path); for Bash it is
    an approximation: any execution file named in a command that writes something."""
    content = msg.get("content")
    for c in content if isinstance(content, list) else []:
        if not isinstance(c, dict) or c.get("type") != "tool_use":
            continue
        given = c.get("input") if isinstance(c.get("input"), dict) else {}
        if c.get("name") in ("Write", "Edit"):
            yield from EXEC.findall(str(given.get("file_path") or ""))
        elif c.get("name") == "Bash":
            command = str(given.get("command") or "")
            if WRITES.search(command):
                yield from EXEC.findall(command)


def cost(u):
    write = u.get("cache_creation_input_tokens") or 0
    hour = u.get("ephemeral_1h_input_tokens") or 0
    return {"input": u.get("input_tokens") or 0,
            "cache write": 2 * hour + 1.25 * (write - hour),
            "cache read": 0.1 * (u.get("cache_read_input_tokens") or 0),
            "output": 5 * (u.get("output_tokens") or 0)}


def subagents(session):
    for path in glob.glob(glob.escape(session[:-6]) + "/subagents/**/*.jsonl", recursive=True):
        try:
            with open(path[:-6] + ".meta.json", encoding="utf-8") as fh:
                role = json.load(fh).get("agentType") or "unknown"
        except (OSError, ValueError, AttributeError):
            role = "unknown"
        yield role, {m.get("id"): usage_of(m) for _, m in messages(path)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=os.getcwd(), help="project directory (default: cwd)")
    ap.add_argument("--all-projects", action="store_true")
    ap.add_argument("--since", default="", help="sessions last active on or after this date")
    ap.add_argument("--until", default="9999", help="sessions last active on or before this date")
    ap.add_argument("--cap", type=int, default=120000)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    base = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"),
                        "projects")
    slug = "*" if a.all_projects else glob.escape(
        re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(a.root)))
    main_cost, sub_cost, roles = (collections.Counter() for _ in range(3))
    context, turns, by_works = [], [], collections.Counter()
    reads = capped = 0
    for session in glob.glob(os.path.join(glob.escape(base), slug, "*.jsonl")):
        usage, works, last = {}, set(), ""
        for ts, m in messages(session):
            last = max(last, ts)
            usage[m.get("id")] = usage_of(m)
            works.update(written_executions(m))
        if not usage or not a.since <= last[:10] <= a.until:
            continue
        turns.append(len(usage))
        session_reads = 0
        for u in usage.values():
            main_cost.update(cost(u))
            r = u.get("cache_read_input_tokens") or 0
            session_reads += r
            capped += min(r, a.cap)
            size = r + (u.get("cache_creation_input_tokens") or 0) + (u.get("input_tokens") or 0)
            if size:
                context.append(size)
        reads += session_reads
        n = len(works)
        by_works["0" if n == 0 else "1" if n == 1 else "2-3" if n < 4 else "4+"] += session_reads
        for role, sub in subagents(session):
            roles[role] += 1
            for u in sub.values():
                sub_cost.update(cost(u))

    total = sum(main_cost.values())
    if not total or not context:
        print("no session usage found for this project and period", file=sys.stderr)
        return 1

    def pct(x, whole):
        return round(100 * x / whole, 1) if whole else 0.0

    out = {
        "sessions": len(turns),
        "turns_per_session_median": statistics.median(turns),
        "context_per_turn_median": int(statistics.median(context)),
        "main_cost_pct": {k: pct(v, total) for k, v in main_cost.items()},
        "subagent_cost_pct_of_all": pct(sum(sub_cost.values()), total + sum(sub_cost.values())),
        "subagent_runs_by_role": dict(roles.most_common()),
        "cache_read_pct_by_works_in_session": {
            k: pct(by_works[k], reads) for k in ("0", "1", "2-3", "4+")},
        "main_cost_saving_ceiling_pct_at_cap": pct(0.1 * (reads - capped), total),
        "cap": a.cap,
    }
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        for k, v in out.items():
            print(f"{k}: " + (", ".join(f"{x} {y}" for x, y in v.items())
                              if isinstance(v, dict) else str(v)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
