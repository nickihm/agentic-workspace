"""Tests for board.py, run against scratch copies of the sample agent board.

Run from the workspace root: python3 -I -B .claude/skills/working-the-agent-board/scripts/test_board.py
"""
import io
import os
import shutil
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import board  # noqa: E402

SAMPLE = ROOT / "Notes/Agent Board/Agent Board.md"


def run(f, *args):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = board.main(["--file", str(f), *args]) or 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            err.write(str(e.code))
    return code, out.getvalue() + err.getvalue()


def bucket_of(text, fragment):
    b = board.Board(text)
    return next(x[0] for x, _, t in b.tasks() if fragment.lower() in board.title(t).lower())


def task_text(f, fragment):
    return next(t for _, _, t in board.Board(f.read_text()).tasks() if fragment.lower() in board.title(t).lower())


class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.f = self.d / "Agent Board.md"
        shutil.copy(SAMPLE, self.f)

    def tearDown(self):
        shutil.rmtree(self.d)

    def add(self, title):
        return run(self.f, "add", title, "--project", "p", "--prompt", "x", "--acceptance", "x", "--impact", "x")

    # --- the sample and the basic commands

    def test_sample_is_clean_and_round_trips(self):
        self.assertEqual(run(self.f, "check"), (0, "ok: every bucket matches its checklists\n"))
        text = self.f.read_text()
        self.assertEqual(board.Board(text).render(), text)
        code, out = run(self.f, "list")
        self.assertIn("## In Progress (1)", out)
        self.assertIn("## Done (1)", out)

    def test_add_goes_to_end_of_backlog_with_all_fields(self):
        code, out = self.add("Write launch announcement")
        self.assertEqual(code, 0, out)
        ts = board.Board(self.f.read_text()).bucket("Backlog")[2]
        self.assertEqual(board.title(ts[-1]), "Write launch announcement")
        self.assertEqual(board.field(ts[-1], "Agent"), "")
        self.assertEqual(board.field(ts[-1], "Cost"), "$0")
        self.assertEqual(run(self.f, "check")[0], 0)
        self.assertNotEqual(self.add("write launch ANNOUNCEMENT")[0], 0)

    def test_claim_moves_to_end_of_in_progress(self):
        code, out = run(self.f, "claim", "broken-link", "--agent", "carol")
        self.assertEqual(code, 0, out)
        text = self.f.read_text()
        self.assertEqual(bucket_of(text, "broken-link"), "in progress")
        self.assertEqual(board.field(board.Board(text).bucket("In Progress")[2][-1], "Agent"), "carol")
        self.assertNotEqual(run(self.f, "claim", "broken-link", "--agent", "dave")[0], 0)

    def test_ticking_last_blocker_moves_back_to_in_progress(self):
        code, out = run(self.f, "tick", "hosting", "budget ceiling")
        self.assertEqual(code, 0, out)
        self.assertIn("moved to In Progress", out)
        text = self.f.read_text()
        self.assertEqual(bucket_of(text, "hosting"), "in progress")
        self.assertIn("- [x] BLOCKED: the user confirms", text)
        self.assertEqual(run(self.f, "check")[0], 0)

    def test_log_blocked_moves_to_blocked(self):
        code, out = run(self.f, "log", "homepage", "the user is away until Monday", "--blocked")
        self.assertEqual(code, 0, out)
        text = self.f.read_text()
        self.assertEqual(bucket_of(text, "homepage"), "blocked")
        self.assertIn("- [ ] BLOCKED: the user is away until Monday", text)

    def test_log_adds_progress_block_when_missing(self):
        run(self.f, "claim", "broken-link", "--agent", "carol")
        code, out = run(self.f, "log", "broken-link", "Picked a link checker")
        self.assertEqual(code, 0, out)
        self.assertIn("**Progress**\n- [x] Picked a link checker", task_text(self.f, "broken-link"))

    def test_done_and_move_refuse_open_items_unless_forced(self):
        code, out = run(self.f, "done", "homepage")
        self.assertNotEqual(code, 0)
        self.assertIn("User review", out)
        self.assertNotEqual(run(self.f, "move", "hosting", "Done")[0], 0)
        self.assertEqual(bucket_of(self.f.read_text(), "hosting"), "blocked")
        run(self.f, "tick", "homepage", "user review")
        self.assertEqual(run(self.f, "done", "homepage")[0], 0)
        self.assertEqual(bucket_of(self.f.read_text(), "homepage"), "done")

    def test_check_reports_stale_states(self):
        text = self.f.read_text()
        text = text.replace("- [ ] BLOCKED: the user confirms", "- [x] BLOCKED: the user confirms")
        text = text.replace("- [x] User confirmed nothing is missing", "- [ ] User confirmed nothing is missing")
        text = text.replace("- **Agent:**\n- **Prompt:** Once", "- **Agent:** dave\n- **Prompt:** Once")
        text = text.replace("- **Cost:** $0\n- **Priority:** The designer", "- **Priority:** The designer")
        self.f.write_text(text)
        code, out = run(self.f, "check")
        self.assertEqual(code, 1)
        for want in ("no open BLOCKED", "in Done with 1 open", "claimed by dave", "missing field line 'Cost'"):
            self.assertIn(want, out)
        code, out = run(self.f, "check", "--agent", "dave")
        self.assertEqual(out.count("\n"), 1, out)

    def test_blocker_in_backlog_is_reported(self):
        run(self.f, "log", "broken-link", "needs a decision", "--open")
        t = self.f.read_text().replace("- [ ] needs a decision", "- [ ] BLOCKED: needs a decision")
        self.f.write_text(t)
        self.assertIn("open BLOCKED: item outside Blocked", run(self.f, "check")[1])

    def test_ambiguous_fragment_refused(self):
        code, out = run(self.f, "tick", "e", "x")
        self.assertNotEqual(code, 0)
        self.assertIn("matches 4 tasks", out)

    def test_dry_run_before_or_after_command_writes_nothing(self):
        before = self.f.read_text()
        for args in (["--dry-run", "claim", "broken-link", "--agent", "carol"],
                     ["claim", "broken-link", "--agent", "carol", "--dry-run"]):
            code, out = run(self.f, *args)
            self.assertEqual(code, 0, out)
            self.assertIn("+- **Agent:** carol", out)
            self.assertEqual(self.f.read_text(), before)

    def test_other_tasks_byte_identical_after_edit(self):
        before = board.Board(self.f.read_text())
        untouched = {board.title(t): t.rstrip("\n") for _, _, t in before.tasks() if "hosting" not in t.lower()}
        run(self.f, "tick", "hosting", "budget ceiling")
        after = {board.title(t): t.rstrip("\n") for _, _, t in board.Board(self.f.read_text()).tasks()}
        for k, v in untouched.items():
            self.assertEqual(after[k], v)
        self.assertTrue(self.f.read_text().startswith("---\ntype: Agent Board"))

    def test_emptied_bucket_keeps_header_and_check_passes(self):
        run(self.f, "tick", "homepage", "user review")
        run(self.f, "done", "homepage")
        self.assertRegex(self.f.read_text(), r"## In Progress\n\n## Blocked")
        self.assertEqual(run(self.f, "check")[0], 0)
        self.assertNotEqual(run(self.d / "nope.md", "list")[0], 0)

    # --- review round 1 fixes

    def test_concurrent_write_aborts_even_when_mtime_is_kept(self):
        real = board.tempfile.mkstemp
        def racing(*a, **k):
            st = os.stat(self.f)
            self.f.write_text(self.f.read_text() + "other agent's edit\n")
            os.utime(self.f, ns=(st.st_atime_ns, st.st_mtime_ns))  # a sync client keeping the old mtime
            return real(*a, **k)
        board.tempfile.mkstemp = racing
        try:
            code, out = run(self.f, "claim", "broken-link", "--agent", "carol")
        finally:
            board.tempfile.mkstemp = real
        self.assertNotEqual(code, 0)
        self.assertIn("changed while this ran", out)
        text = self.f.read_text()
        self.assertIn("other agent's edit", text)
        self.assertNotIn("carol", text)
        self.assertEqual([p.name for p in self.d.iterdir()], ["Agent Board.md"])  # no temp file left

    def test_claim_with_nbsp_agent_line_and_backslash_name(self):
        self.f.write_text(self.f.read_text().replace("- **Agent:**\n- **Prompt:** Once", "-\u00a0**Agent:**\n- **Prompt:** Once"))
        code, out = run(self.f, "claim", "broken-link", "--agent", "team\\gamma")
        self.assertEqual(code, 0, out)
        self.assertEqual(board.field(task_text(self.f, "broken-link"), "Agent"), "team\\gamma")

    def test_claim_refuses_missing_agent_line_and_done_tasks(self):
        self.f.write_text(self.f.read_text().replace("- **Agent:**\n- **Prompt:** Once", "- **Prompt:** Once"))
        code, out = run(self.f, "claim", "broken-link", "--agent", "carol")
        self.assertNotEqual(code, 0)
        self.assertIn("no '- **Agent:**' line", out)
        self.assertEqual(bucket_of(self.f.read_text(), "broken-link"), "backlog")
        t = self.f.read_text().replace("- **Agent:** researcher\n- **Prompt:** List", "- **Agent:**\n- **Prompt:** List")
        self.f.write_text(t)
        self.assertIn("is in Done", run(self.f, "claim", "page list", "--agent", "carol")[1])

    def test_line_breaks_in_arguments_refused(self):
        before = self.f.read_text()
        self.assertNotEqual(run(self.f, "log", "homepage", "one\n## Done\n### Fake")[0], 0)
        self.assertNotEqual(self.add("Two\r\n## Blocked")[0], 0)
        self.assertEqual(self.f.read_text(), before)

    def test_exact_title_or_item_wins_over_longer_match(self):
        self.assertEqual(self.add("Draft the new homepage")[0], 0)
        code, out = run(self.f, "claim", "Draft the new homepage", "--agent", "carol")
        self.assertEqual(code, 0, out)
        self.assertEqual(bucket_of(self.f.read_text(), "Draft the new homepage copy"), "in progress")
        run(self.f, "log", "hosting", "Write the comparison note draft", "--open")
        code, out = run(self.f, "tick", "hosting", "Write the comparison note")
        self.assertEqual(code, 0, out)
        self.assertIn("- [ ] Write the comparison note draft", self.f.read_text())

    def test_nbsp_from_obsidian_still_matches_and_ticks(self):
        t = self.f.read_text().replace("- **Agent:** researcher", "- **Agent:**\u00a0researcher")
        t = t.replace("- [ ] Write the comparison note", "- [\u00a0] Write the comparison note")
        self.f.write_text(t)
        self.assertEqual(run(self.f, "check", "--agent", "researcher")[0], 0)
        self.assertEqual(run(self.f, "tick", "hosting", "budget\u00a0ceiling")[0], 0)
        self.assertEqual(run(self.f, "tick", "hosting", "comparison note")[0], 0)
        self.assertIn("- [x] Write the comparison note", self.f.read_text())

    def test_file_mode_symlink_and_crlf_kept(self):
        os.chmod(self.f, 0o644)
        link = self.d / "link.md"
        link.symlink_to(self.f)
        self.f.write_bytes(self.f.read_bytes().replace(b"\n", b"\r\n"))
        code, out = run(link, "claim", "broken-link", "--agent", "carol")
        self.assertEqual(code, 0, out)
        self.assertTrue(link.is_symlink())
        self.assertEqual(stat.S_IMODE(os.stat(self.f).st_mode), 0o644)
        raw = self.f.read_bytes()
        self.assertIn(b"carol", raw)
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))

    def test_headings_in_frontmatter_or_code_are_not_buckets(self):
        t = self.f.read_text().replace("tags:\n", "note: |\n  ## not a bucket\ntags:\n", 1)
        t = t.replace("- [ ] User review", "- [ ] User review\n```\n## not a bucket either\n```", 1)
        self.f.write_text(t)
        self.assertEqual(run(self.f, "check"), (0, "ok: every bucket matches its checklists\n"))
        self.assertEqual(board.Board(t).render(), t)

    # --- review round 2 fixes

    def test_unicode_line_separators_refused_and_not_split(self):
        before = self.f.read_text()
        self.assertNotEqual(run(self.f, "log", "homepage", "ok\x85## Done\x85### Fake task")[0], 0)
        self.assertNotEqual(self.add("Real\u2028## In Progress")[0], 0)
        self.assertEqual(self.f.read_text(), before)
        t = before.replace("- [ ] User review", "- [ ] User review\u2028### Not a task", 1)
        self.f.write_text(t)
        self.assertNotIn("Not a task", run(self.f, "list")[1])
        self.assertEqual(board.Board(t).render(), t)

    def test_nbsp_heading_and_tilde_fence(self):
        t = self.f.read_text().replace("### Set up a weekly", "###\u00a0Set up a weekly")
        t = t.replace("- [ ] User review", "- [ ] User review\n~~~\n## Fake\n~~~", 1)
        self.f.write_text(t)
        code, out = run(self.f, "list")
        self.assertIn("## Backlog (1)", out)
        self.assertNotIn("Fake", out)
        self.assertEqual(run(self.f, "check")[0], 0)

    def test_mixed_line_endings_kept(self):
        raw = self.f.read_bytes().replace(b"# Agent Board\n", b"# Agent Board\r\n", 1)
        self.f.write_bytes(raw)
        self.assertEqual(run(self.f, "claim", "broken-link", "--agent", "carol")[0], 0)
        new = self.f.read_bytes()
        self.assertEqual(new.count(b"\r\n"), 1)
        self.assertIn(b"carol", new)

    def test_claiming_blocked_task_keeps_it_blocked(self):
        t = self.f.read_text().replace("- **Agent:** researcher\n- **Prompt:** Compare", "- **Agent:**\n- **Prompt:** Compare")
        self.f.write_text(t)
        code, out = run(self.f, "claim", "hosting", "--agent", "carol")
        self.assertEqual(code, 0, out)
        self.assertEqual(bucket_of(self.f.read_text(), "hosting"), "blocked")
        self.assertEqual(run(self.f, "check")[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
