#!/usr/bin/env python3
"""Read, check and safely edit Notes/Agent Board/Agent Board.md.

Every edit re-reads the file, changes only the task it names, keeps every
other byte as it was, and refuses to write if the file changed between the
read and the write (another agent, or Obsidian saving a stale buffer).

Usage:
    board.py list
    board.py check [--agent NAME]
    board.py add TITLE --project P --prompt T --acceptance T --impact T [--cost T] [--depends T] [--priority T]
    board.py claim TITLE --agent NAME
    board.py log TITLE TEXT [--open | --blocked]
    board.py tick TITLE TEXT
    board.py move TITLE BUCKET
    board.py done TITLE [--force]

TITLE and TEXT match case-insensitively on a fragment. An exact match wins;
otherwise a fragment that matches more than one task or item is refused.
Add --dry-run to see the diff without writing, and --file PATH to use
another board file; both work before or after the command.
"""

import argparse
import difflib
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

BUCKETS = ["In Progress", "Blocked", "Backlog", "Done"]
FIELDS = ["Project", "Agent", "Prompt", "Acceptance", "Expected impact", "Cost", "Depends on", "Priority"]
REQUIRED = FIELDS[:6]
DEFAULT = Path(__file__).resolve().parents[4] / "Notes" / "Agent Board" / "Agent Board.md"
OPEN_BOX = re.compile(r"\[[ \u00a0]\]")


def norm(s):
    return " ".join(s.replace("\u00a0", " ").replace("\u202f", " ").split()).lower()


def lines(text, keepends=False):
    """Split on "\n" only, like Markdown and Obsidian (str.splitlines also splits on U+2028, NEL, ...)."""
    out = [p for p in re.split(r"(?<=\n)", text) if p]
    return out if keepends else [p[:-1] if p.endswith("\n") else p for p in out]


def heading_starts(text, level, frontmatter=False):
    """Offsets of level-N heading lines, skipping YAML frontmatter and fenced code."""
    pat = re.compile("#" * level + "[ \u00a0]")
    out, pos, fence, front = [], 0, "", frontmatter and text.startswith("---\n")
    for n, line in enumerate(lines(text, True)):
        s = line.rstrip("\r\n")
        marker = s.lstrip()[:3]
        if front:
            front = not (n > 0 and s == "---")
        elif marker in ("```", "~~~") and (not fence or marker == fence):
            fence = "" if fence else marker
        elif not fence and pat.match(line):
            out.append(pos)
        pos += len(line)
    return out


def cut(text, starts):
    return [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]


class Board:
    """The file as exact text slices: preamble, then per bucket a header and its tasks."""

    def __init__(self, text):
        starts = heading_starts(text, 2, frontmatter=True)
        self.preamble = text[:starts[0]] if starts else text
        self.buckets = []  # [name, head_text, [task_text, ...]]
        for part in cut(text, starts):
            t = heading_starts(part, 3)
            head = part[:t[0]] if t else part
            self.buckets.append([norm(lines(head)[0][3:]), head, cut(part, t)])

    def render(self):
        return self.preamble + "".join(h + "".join(ts) for _, h, ts in self.buckets)

    def bucket(self, name):
        for b in self.buckets:
            if b[0] == norm(name):
                return b
        sys.exit(f"no '## {name}' section in the agent board")

    def tasks(self):
        for b in self.buckets:
            for i, t in enumerate(b[2]):
                yield b, i, t

    def find(self, fragment):
        hits = [(b, i, t) for b, i, t in self.tasks() if norm(fragment) in norm(title(t))]
        exact = [h for h in hits if norm(title(h[2])) == norm(fragment)]
        if len(exact) == 1:
            return exact[0]
        if len(hits) != 1:
            names = ", ".join(repr(title(t)) for _, _, t in hits) or "none"
            sys.exit(f"'{fragment}' matches {len(hits)} tasks ({names}); use a longer fragment or the full title")
        return hits[0]

    def put(self, bucket, text):
        head = self.bucket(bucket)
        ts = head[2]
        if ts and not ts[-1].endswith("\n\n"):
            ts[-1] = ts[-1].rstrip("\n") + "\n\n"
        if not ts and not head[1].endswith("\n\n"):
            head[1] = head[1].rstrip("\n") + "\n\n"
        ts.append(text.rstrip("\n") + "\n\n")

    def move(self, b, i, to):
        self.put(to, b[2].pop(i))


def title(task):
    return lines(task)[0][4:].strip()


def field(task, name):
    m = re.search(rf"(?m)^- \*\*{re.escape(name)}:\*\*(.*)$", task.replace("\u00a0", " "))
    return m.group(1).strip() if m else None


def items(task):
    """(line_index, checked, text) for every checklist item in the task."""
    out = []
    for n, line in enumerate(lines(task)):
        m = re.match(r"^\s*- \[( |x|X)\] (.*)$", line.replace("\u00a0", " "))
        if m:
            out.append((n, m.group(1) != " ", m.group(2).strip()))
    return out


def open_items(task):
    return [x for _, done, x in items(task) if not done]


def blocked_open(task):
    return [x for x in open_items(task) if x.startswith("BLOCKED:")]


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
        opened, blocked = open_items(t), blocked_open(t)
        if b[0] == "blocked" and not blocked:
            say("in Blocked but no open BLOCKED: item; move it to In Progress")
        if b[0] != "blocked" and blocked:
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


def save(path, raw, nl, mtime, before, board, dry):
    after = board.render()
    diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), str(path), str(path), n=1))
    if dry or not diff:
        print(diff or "no change")
        return
    data = (after.replace("\n", nl) if nl != "\n" else after).encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".agent-board-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(tmp, stat.S_IMODE(os.stat(path).st_mode))
        if os.stat(path).st_mtime_ns != mtime or path.read_bytes() != raw:
            sys.exit("the agent board changed while this ran; nothing written. Run the command again.")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    left = problems(Board(after))
    print(diff, end="")
    print("check:", "ok" if not left else f"{len(left)} problem(s); run `check`")


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--file", type=Path, default=argparse.SUPPRESS)
    common.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument("--file", type=Path, default=DEFAULT)
    p.add_argument("--dry-run", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    new = lambda name: sub.add_parser(name, parents=[common])
    new("list")
    new("check").add_argument("--agent")
    a = new("add"); a.add_argument("title")
    for f in ("project", "prompt", "acceptance", "impact"):
        a.add_argument(f"--{f}", required=True)
    a.add_argument("--cost", default="$0"); a.add_argument("--depends"); a.add_argument("--priority")
    c = new("claim"); c.add_argument("title"); c.add_argument("--agent", required=True)
    lg = new("log"); lg.add_argument("title"); lg.add_argument("text")
    g = lg.add_mutually_exclusive_group(); g.add_argument("--open", action="store_true"); g.add_argument("--blocked", action="store_true")
    t = new("tick"); t.add_argument("title"); t.add_argument("text")
    m = new("move"); m.add_argument("title"); m.add_argument("bucket", choices=BUCKETS)
    d = new("done"); d.add_argument("title"); d.add_argument("--force", action="store_true")
    a_ = p.parse_args(argv)

    for k, v in vars(a_).items():
        if isinstance(v, str) and v and v.splitlines() != [v]:
            sys.exit(f"--{k.replace('_', '-')} has a line break; each value must be one line")

    path = a_.file.resolve()
    if not path.is_file():
        sys.exit(f"no agent board at {path}")
    mtime = os.stat(path).st_mtime_ns
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    nl = "\r\n" if "\n" in text and text.count("\r\n") == text.count("\n") else "\n"
    before = text.replace("\r\n", "\n") if nl == "\r\n" else text  # mixed endings: keep every byte as is
    board = Board(before)

    if a_.cmd == "list":
        for name, _, ts in board.buckets:
            print(f"## {name.title()} ({len(ts)})")
            for task in ts:
                print(f"  - {title(task)} | agent: {field(task, 'Agent') or '-'} | open items: {len(open_items(task))}")
        return 0
    if a_.cmd == "check":
        found = problems(board, a_.agent)
        print("\n".join(found) if found else "ok: every bucket matches its checklists")
        return 1 if found else 0

    if a_.cmd == "add":
        if any(norm(a_.title) == norm(title(t)) for _, _, t in board.tasks()):
            sys.exit(f"a task named '{a_.title}' already exists")
        new_lines = [f"### {a_.title}", f"- **Project:** {a_.project}", "- **Agent:**", f"- **Prompt:** {a_.prompt}",
                 f"- **Acceptance:** {a_.acceptance}", f"- **Expected impact:** {a_.impact}", f"- **Cost:** {a_.cost}"]
        new_lines += [f"- **Depends on:** {a_.depends}"] if a_.depends else []
        new_lines += [f"- **Priority:** {a_.priority}"] if a_.priority else []
        board.put("Backlog", "\n".join(new_lines))
    else:
        b, i, task = board.find(a_.title)
        if a_.cmd == "claim":
            if b[0] == "done":
                sys.exit(f"'{title(task)}' is in Done; move it out first if it needs more work")
            if field(task, "Agent"):
                sys.exit(f"already claimed by {field(task, 'Agent')}")
            new_task, n = re.subn(r"(?m)^-[ \u00a0]\*\*Agent:\*\*.*$", lambda _: f"- **Agent:** {a_.agent}", task, count=1)
            if not n:
                sys.exit(f"'{title(task)}' has no '- **Agent:**' line; add one, then claim it")
            b[2][i] = new_task
            if b[0] == "blocked" and blocked_open(new_task):
                print("claimed; it stays in Blocked until its BLOCKED: item is ticked")
            else:
                board.move(b, i, "In Progress")
        elif a_.cmd == "log":
            text = f"BLOCKED: {a_.text}" if a_.blocked else a_.text
            b[2][i] = append_item(task, f"- [{' ' if a_.open or a_.blocked else 'x'}] {text}")
            if a_.blocked and b[0] != "blocked":
                board.move(b, i, "Blocked")
        elif a_.cmd == "tick":
            hits = [(n, x) for n, done, x in items(task) if not done and norm(a_.text) in norm(x)]
            exact = [h for h in hits if norm(h[1]) == norm(a_.text)]
            if len(exact) == 1:
                hits = exact
            if len(hits) != 1:
                sys.exit(f"'{a_.text}' matches {len(hits)} open items in '{title(task)}'; use the item's full text")
            parts = lines(task, True)
            parts[hits[0][0]], n = OPEN_BOX.subn("[x]", parts[hits[0][0]], count=1)
            if not n:
                sys.exit(f"could not tick '{hits[0][1]}'")
            b[2][i] = "".join(parts)
            if b[0] == "blocked" and not blocked_open(b[2][i]):
                board.move(b, i, "In Progress")
                print("last BLOCKED: item ticked; moved to In Progress")
        elif a_.cmd == "move":
            if norm(a_.bucket) == b[0]:
                sys.exit(f"already in {a_.bucket}")
            if a_.bucket == "Done" and open_items(task):
                sys.exit("open items left; use `done` (with --force if Acceptance is met anyway)")
            board.move(b, i, a_.bucket)
        elif a_.cmd == "done":
            opened = open_items(task)
            if opened and not a_.force:
                sys.exit("open items left (tick them, or --force if Acceptance is met anyway):\n  " + "\n  ".join(opened))
            board.move(b, i, "Done")
    save(path, raw, nl, mtime, before, board, a_.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
