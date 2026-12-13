"""Tests for backlog.py, run against scratch copies of the sample backlog."""
import io
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

WT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(WT / ".claude/skills/working-the-backlog/scripts"))
import backlog  # noqa: E402

SAMPLE = WT / "Notes/Backlog/Backlog for Agents.md"


def run(f, *args):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = backlog.main(["--file", str(f), *args]) or 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            err.write(str(e.code))
    return code, out.getvalue() + err.getvalue()


def bucket_of(text, fragment):
    b = backlog.Board(text)
    return next(x[0] for x, _, t in b.tasks() if fragment.lower() in backlog.title(t).lower())


class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.f = self.d / "Backlog for Agents.md"
        shutil.copy(SAMPLE, self.f)

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_sample_is_clean_and_round_trips(self):
        self.assertEqual(run(self.f, "check"), (0, "ok: every bucket matches its checklists\n"))
        text = self.f.read_text()
        self.assertEqual(backlog.Board(text).render(), text)
        code, out = run(self.f, "list")
        self.assertIn("## In Progress (1)", out)
        self.assertIn("## Done (1)", out)

    def test_add_goes_to_end_of_backlog_with_all_fields(self):
        code, out = run(self.f, "add", "Write launch announcement", "--project", "website-refresh",
                        "--prompt", "Draft a short post.", "--acceptance", "Posted draft.", "--impact", "People hear about it.")
        self.assertEqual(code, 0, out)
        b = backlog.Board(self.f.read_text())
        ts = b.bucket("Backlog")[2]
        self.assertEqual(backlog.title(ts[-1]), "Write launch announcement")
        self.assertEqual(backlog.field(ts[-1], "Agent"), "")
        self.assertEqual(backlog.field(ts[-1], "Cost"), "$0")
        self.assertEqual(run(self.f, "check")[0], 0)
        self.assertNotEqual(run(self.f, "add", "write launch ANNOUNCEMENT", "--project", "x", "--prompt", "x",
                                "--acceptance", "x", "--impact", "x")[0], 0)

    def test_claim_moves_to_end_of_in_progress(self):
        code, out = run(self.f, "claim", "broken-link", "--agent", "carol")
        self.assertEqual(code, 0, out)
        text = self.f.read_text()
        self.assertEqual(bucket_of(text, "broken-link"), "in progress")
        ip = backlog.Board(text).bucket("In Progress")[2]
        self.assertEqual(backlog.field(ip[-1], "Agent"), "carol")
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
        task = next(t for _, _, t in backlog.Board(self.f.read_text()).tasks() if "broken-link" in t)
        self.assertIn("**Progress**\n- [x] Picked a link checker", task)

    def test_done_refuses_open_items_unless_forced(self):
        code, out = run(self.f, "done", "homepage")
        self.assertNotEqual(code, 0)
        self.assertIn("User review", out)
        self.assertEqual(bucket_of(self.f.read_text(), "homepage"), "in progress")
        run(self.f, "tick", "homepage", "user review")
        self.assertEqual(run(self.f, "done", "homepage")[0], 0)
        self.assertEqual(bucket_of(self.f.read_text(), "homepage"), "done")

    def test_check_reports_stale_states(self):
        text = self.f.read_text()
        text = text.replace("- [ ] BLOCKED: the user confirms", "- [x] BLOCKED: the user confirms")  # blocker done, still in Blocked
        text = text.replace("- [x] User confirmed nothing is missing", "- [ ] User confirmed nothing is missing")  # Done with open item
        text = text.replace("- **Agent:**\n- **Prompt:** Once", "- **Agent:** dave\n- **Prompt:** Once")  # claimed but in Backlog
        text = text.replace("- **Cost:** $0\n- **Priority:** The designer", "- **Priority:** The designer")  # missing field
        self.f.write_text(text)
        code, out = run(self.f, "check")
        self.assertEqual(code, 1)
        for want in ("no open BLOCKED", "in Done with 1 open", "claimed by dave", "missing field line 'Cost'"):
            self.assertIn(want, out)
        code, out = run(self.f, "check", "--agent", "dave")
        self.assertEqual(out.count("\n"), 1, out)

    def test_ambiguous_fragment_refused(self):
        code, out = run(self.f, "tick", "e", "x")
        self.assertNotEqual(code, 0)
        self.assertIn("matches 4 tasks", out)

    def test_dry_run_writes_nothing(self):
        before = self.f.read_text()
        code, out = run(self.f, "--dry-run", "claim", "broken-link", "--agent", "carol")
        self.assertEqual(code, 0)
        self.assertIn("+- **Agent:** carol", out)
        self.assertEqual(self.f.read_text(), before)

    def test_concurrent_change_aborts_write(self):
        real_save = backlog.save
        def racing_save(path, before, mtime, board, dry):
            path.write_text(path.read_text() + "\n")  # another writer lands first
            os.utime(path, ns=(mtime + 5_000_000_000, mtime + 5_000_000_000))
            return real_save(path, before, mtime, board, dry)
        backlog.save = racing_save
        try:
            code, out = run(self.f, "claim", "broken-link", "--agent", "carol")
        finally:
            backlog.save = real_save
        self.assertNotEqual(code, 0)
        self.assertIn("changed while this ran", out)
        self.assertNotIn("carol", self.f.read_text())

    def test_other_tasks_byte_identical_after_edit(self):
        before = backlog.Board(self.f.read_text())
        untouched = {backlog.title(t): t.rstrip("\n") for _, _, t in before.tasks() if "hosting" not in t.lower()}
        run(self.f, "tick", "hosting", "budget ceiling")
        after = {backlog.title(t): t.rstrip("\n") for _, _, t in backlog.Board(self.f.read_text()).tasks()}
        for k, v in untouched.items():
            self.assertEqual(after[k], v)
        self.assertTrue(self.f.read_text().startswith("---\ntype: Agent Backlog"))

    def test_nbsp_from_obsidian_still_matches(self):
        self.f.write_text(self.f.read_text().replace("- **Agent:** researcher", "- **Agent:**\u00a0researcher"))
        self.assertEqual(run(self.f, "check", "--agent", "researcher")[0], 0)
        self.assertEqual(run(self.f, "tick", "hosting", "budget\u00a0ceiling")[0], 0)

    def test_empty_bucket_and_missing_file(self):
        run(self.f, "move", "homepage", "Backlog")
        text = self.f.read_text()
        self.assertRegex(text, r"## In Progress\n\n## Blocked")
        self.assertIn("buckets", "buckets")
        self.assertNotEqual(run(self.d / "nope.md", "list")[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
