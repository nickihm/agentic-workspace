#!/usr/bin/env python3
"""Read, check and safely edit Notes/Backlog/Backlog for Agents.md.

Every edit re-reads the file, changes only the task it names, keeps every
other byte as it was, and refuses to write if the file changed between the
read and the write (another agent, or Obsidian saving a stale buffer).

Usage:
    backlog.py list
    backlog.py check [--agent NAME]
    backlog.py add TITLE --project P --prompt T --acceptance T --impact T [--cost T] [--depends T] [--priority T]
    backlog.py claim TITLE --agent NAME
    backlog.py log TITLE TEXT [--open | --blocked]
    backlog.py tick TITLE TEXT
    backlog.py move TITLE BUCKET
    backlog.py done TITLE [--force]

TITLE and TEXT match case-insensitively on a fragment; a fragment that
matches more than one task or item is refused. Add --dry-run to see the diff
without writing, and --file PATH to use another backlog file.
"""

import argparse
import difflib
import os
import re
import sys
import tempfile
from pathlib import Path

BUCKETS = ["In Progress", "Blocked", "Backlog", "Done"]
FIELDS = ["Project", "Agent", "Prompt", "Acceptance", "Expected impact", "Cost", "Depends on", "Priority"]
REQUIRED = FIELDS[:6]
DEFAULT = Path(__file__).resolve().parents[4] / "Notes" / "Backlog" / "Backlog for Agents.md"


def norm(s):
    return " ".join(s.replace("\u00a0", " ").replace("\u202f", " ").split()).lower()


class Board:
    """The file as exact text slices: preamble, then per bucket a header and its tasks."""

    def __init__(self, text):
        self.text = text
        parts = re.split(r"(?m)^(?=## )", text)
        self.preamble = parts[0]  # everything before the first bucket (frontmatter, title); "" if none
        self.buckets = []  # [name, head_text, [task_text, ...]]
        for part in parts[1:]:
            chunks = re.split(r"(?m)^(?=### )", part)
            name = norm(chunks[0].splitlines()[0][3:])
            self.buckets.append([name, chunks[0], chunks[1:]])

    def render(self):
        return self.preamble + "".join(h + "".join(ts) for _, h, ts in self.buckets)

    def bucket(self, name):
        for b in self.buckets:
            if b[0] == norm(name):
                return b
        sys.exit(f"no '## {name}' section in the backlog")

    def tasks(self):
        for b in self.buckets:
            for i, t in enumerate(b[2]):
                yield b, i, t

    def find(self, fragment):
        hits = [(b, i, t) for b, i, t in self.tasks() if norm(fragment) in norm(title(t))]
        if len(hits) != 1:
            names = ", ".join(repr(title(t)) for _, _, t in hits) or "none"
            sys.exit(f"'{fragment}' matches {len(hits)} tasks ({names}); use a longer fragment")
        return hits[0]

    def put(self, bucket, text, end=True):
        ts = self.bucket(bucket)[2]
        if ts and not ts[-1].endswith("\n\n"):
            ts[-1] = ts[-1].rstrip("\n") + "\n\n"
        head = self.bucket(bucket)
        if not ts and not head[1].endswith("\n\n"):
            head[1] = head[1].rstrip("\n") + "\n\n"
        ts.append(text.rstrip("\n") + "\n\n")

    def move(self, b, i, to):
        text = b[2].pop(i)
        self.put(to, text)
        return text


def title(task):
    return task.splitlines()[0][4:].strip()


def field(task, name):
    m = re.search(rf"(?m)^- \*\*{re.escape(name)}:\*\*(.*)$", task.replace("\u00a0", " "))
    return m.group(1).strip() if m else None


def items(task):
    """(line_index, checked, text) for every checklist item in the task."""
    out = []
    for n, line in enumerate(task.splitlines()):
        m = re.match(r"^\s*- \[( |x|X)\] (.*)$", line.replace("\u00a0", " "))
        if m:
            out.append((n, m.group(1) != " ", m.group(2)))
    return out


def blocked_open(task):
    return [t for _, done, t in items(task) if not done and t.startswith("BLOCKED:")]


def append_item(task, line):
    body = task.rstrip("\n")
    if "**Progress**" not in task.replace("\u00a0", " "):
        body += "\n\n**Progress**"
    return body + "\n" + line + "\n\n"


def problems(board, agent=None):
    out = []
    for b, _, t in board.tasks():
        name, owner = title(t), field(t, "Agent")
        if agent and norm(owner or "") != norm(agent):
            continue
        say = lambda msg: out.append(f"[{b[0]}] {name}: {msg}")
        present = [f for f in FIELDS if field(t, f) is not None]
        for f in REQUIRED:
            if field(t, f) is None:
                say(f"missing field line '{f}'")
        if present != [f for f in FIELDS if f in present]:
            say("field lines out of order (" + ", ".join(present) + ")")
        opened = [x for _, done, x in items(t) if not done]
        blocked = blocked_open(t)
        if b[0] == "blocked" and not blocked:
            say("in Blocked but no open BLOCKED: item; tick-through finished? move it to In Progress")
        if b[0] in ("in progress", "done", "backlog") and blocked:
            say(f"open BLOCKED: item outside Blocked: {blocked[0][:70]}")
        if b[0] == "done" and opened:
            say(f"in Done with {len(opened)} open item(s): {opened[0][:70]}")
        if b[0] in ("in progress", "blocked") and not owner:
            say("no Agent on a started task")
        if b[0] == "backlog" and owner:
            say(f"claimed by {owner} but still in Backlog; move it to In Progress")
    names = [b[0] for b in board.buckets]
    if names != [norm(x) for x in BUCKETS]:
        out.insert(0, f"buckets are {names}, expected {[norm(x) for x in BUCKETS]} in that order")
    return out


def save(path, before, mtime, board, dry):
    after = board.render()
    diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), str(path), str(path), n=1))
    if dry or not diff:
        print(diff or "no change")
        return
    if os.stat(path).st_mtime_ns != mtime:
        sys.exit("the backlog changed while this ran; nothing written. Run the command again.")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".backlog-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(after)
    os.replace(tmp, path)
    left = problems(Board(path.read_text(encoding="utf-8")))
    print(diff, end="")
    print("check:", "ok" if not left else f"{len(left)} problem(s); run `check`")


def main(argv=None):
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("--file", type=Path, default=DEFAULT)
    p.add_argument("--dry-run", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    c = sub.add_parser("check"); c.add_argument("--agent")
    a = sub.add_parser("add"); a.add_argument("title")
    for f in ("project", "prompt", "acceptance", "impact"):
        a.add_argument(f"--{f}", required=True)
    a.add_argument("--cost", default="$0"); a.add_argument("--depends"); a.add_argument("--priority")
    c = sub.add_parser("claim"); c.add_argument("title"); c.add_argument("--agent", required=True)
    lg = sub.add_parser("log"); lg.add_argument("title"); lg.add_argument("text")
    g = lg.add_mutually_exclusive_group(); g.add_argument("--open", action="store_true"); g.add_argument("--blocked", action="store_true")
    t = sub.add_parser("tick"); t.add_argument("title"); t.add_argument("text")
    m = sub.add_parser("move"); m.add_argument("title"); m.add_argument("bucket", choices=BUCKETS)
    d = sub.add_parser("done"); d.add_argument("title"); d.add_argument("--force", action="store_true")
    a_ = p.parse_args(argv)

    path = a_.file
    if not path.is_file():
        sys.exit(f"no backlog at {path}")
    mtime = os.stat(path).st_mtime_ns
    before = path.read_text(encoding="utf-8")
    board = Board(before)

    if a_.cmd == "list":
        for name, _, ts in board.buckets:
            print(f"## {name.title()} ({len(ts)})")
            for t in ts:
                opened = sum(1 for _, done, _x in items(t) if not done)
                print(f"  - {title(t)} | agent: {field(t, 'Agent') or '-'} | open items: {opened}")
        return 0
    if a_.cmd == "check":
        found = problems(board, a_.agent)
        print("\n".join(found) if found else "ok: every bucket matches its checklists")
        return 1 if found else 0

    if a_.cmd == "add":
        if any(norm(a_.title) == norm(title(t)) for _, _, t in board.tasks()):
            sys.exit(f"a task named '{a_.title}' already exists")
        lines = [f"### {a_.title}", f"- **Project:** {a_.project}", "- **Agent:**", f"- **Prompt:** {a_.prompt}",
                 f"- **Acceptance:** {a_.acceptance}", f"- **Expected impact:** {a_.impact}", f"- **Cost:** {a_.cost}"]
        lines += [f"- **Depends on:** {a_.depends}"] if a_.depends else []
        lines += [f"- **Priority:** {a_.priority}"] if a_.priority else []
        board.put("Backlog", "\n".join(lines))
    else:
        b, i, task = board.find(a_.title)
        if a_.cmd == "claim":
            if field(task, "Agent"):
                sys.exit(f"already claimed by {field(task, 'Agent')}")
            b[2][i] = re.sub(r"(?m)^- \*\*Agent:\*\*.*$", f"- **Agent:** {a_.agent}", task, count=1)
            board.move(b, i, "In Progress")
        elif a_.cmd == "log":
            text = f"BLOCKED: {a_.text}" if a_.blocked else a_.text
            b[2][i] = append_item(task, f"- [{' ' if a_.open or a_.blocked else 'x'}] {text}")
            if a_.blocked and b[0] != "blocked":
                board.move(b, i, "Blocked")
        elif a_.cmd == "tick":
            hits = [(n, x) for n, done, x in items(task) if not done and norm(a_.text) in norm(x)]
            if len(hits) != 1:
                sys.exit(f"'{a_.text}' matches {len(hits)} open items in '{title(task)}'")
            lines = task.splitlines(True)
            lines[hits[0][0]] = lines[hits[0][0]].replace("[ ]", "[x]", 1)
            b[2][i] = "".join(lines)
            if b[0] == "blocked" and not blocked_open(b[2][i]):
                board.move(b, i, "In Progress")
                print("last BLOCKED: item ticked; moved to In Progress")
        elif a_.cmd == "move":
            if norm(a_.bucket) == b[0]:
                sys.exit(f"already in {a_.bucket}")
            board.move(b, i, a_.bucket)
        elif a_.cmd == "done":
            opened = [x for _, done, x in items(task) if not done]
            if opened and not a_.force:
                sys.exit("open items left (tick them, or --force if Acceptance is met anyway):\n  " + "\n  ".join(opened))
            board.move(b, i, "Done")
    save(path, before, mtime, board, a_.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
