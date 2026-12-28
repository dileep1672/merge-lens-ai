import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from merge_lens import cli, core


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / "state"
        self.path = self.root / "app.py"
        self.path.write_bytes(b"x=1\n")
        self.old = cli.snapshot(self.path)

    def save(self):
        with contextlib.redirect_stdout(io.StringIO()):
            cli.apply(self.path, self.old, b"x=2\n", self.state)
        return next(self.state.iterdir()).name

    def test_restore(self):
        self.path.chmod(0o755)
        self.old = cli.snapshot(self.path)
        key = self.save()
        self.assertEqual(self.path.read_bytes(), b"x=2\n")
        cli.undo(self.state, key)
        self.assertEqual(cli.snapshot(self.path), self.old)

    def test_stale_review(self):
        self.path.write_text("new")
        with self.assertRaises(ValueError):
            self.save()
        self.assertEqual(self.path.read_text(), "new")

    def test_stale_restore(self):
        key = self.save()
        self.path.write_text("later")
        with self.assertRaises(ValueError):
            cli.undo(self.state, key)

    def test_tampered_backup(self):
        key = self.save()
        (self.state / key / "original").write_text("changed")
        with self.assertRaises(ValueError):
            cli.undo(self.state, key)

    def test_unsafe_inputs(self):
        link = self.root / "link"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            cli.snapshot(link)
        for data in (b"\0", b"x" * (cli.LIMIT + 1), b"\xff"):
            self.path.write_bytes(data)
            with self.assertRaises(ValueError):
                cli.snapshot(self.path)

    def test_validation(self):
        for ext in [".py", ".json", ".toml"]:
            with self.assertRaises((SyntaxError, ValueError)):
                cli.validate(self.path.with_suffix(ext), "[")

    @patch("merge_lens.core.http.client.HTTPConnection")
    def test_credentials(self, connection):
        with self.assertRaises(ValueError):
            core.ask("local", {"ours": "password = 'demo'"})
        connection.assert_not_called()

    def test_git_workflow(self):
        def git(*args):
            return subprocess.run(
                ["git", *args], cwd=self.root, capture_output=True, check=True
            ).stdout

        git("init", "-b", "main")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "test@example.org")
        git("config", "commit.gpgsign", "false")
        git("config", "merge.conflictStyle", "diff3")
        second = self.root / "another file.py"
        for name, i in [("base", 1), ("other", 2), ("main", 3)]:
            if i == 2:
                git("switch", "-c", "other")
            if i == 3:
                git("switch", "main")
            for p in (second, self.path):
                p.write_text(f"x={i}\n")
            git("add", ".")
            git("commit", "-m", name)
        with self.assertRaises(subprocess.CalledProcessError):
            git("merge", "other")
        index = git("ls-files", "-u")
        before = self.path.read_bytes()

        def run(*args):
            return subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve().with_name("lens.py")),
                    *args,
                ],
                check=False,
                cwd=self.root,
                capture_output=True,
            )

        self.assertEqual(run("--all").returncode, 1)
        preview = run("--all", "--choose", "ours")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(preview.stdout.count(b" x=3"), 2)
        self.assertEqual(run("--all", "--choose", "ours", "--apply").returncode, 1)
        args = ("app.py", "--choose", "theirs", "--out", "result.py")
        self.assertEqual(run(*args).returncode, 0)
        self.assertEqual((self.root / "result.py").read_text(), "x=2\n")
        self.assertEqual(run(*args).returncode, 1)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(git("ls-files", "-u"), index)
