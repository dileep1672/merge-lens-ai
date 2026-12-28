"""Command line review and recovery."""

import argparse
import difflib
import hashlib
import http.client
import json
import os
import stat
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from .core import parse, resolve

LIMIT = 2 * 1024 * 1024


def snapshot(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
        raise ValueError("Expected a single-link regular file up to 2 MiB")
    raw = path.read_bytes()
    text = raw.decode("utf8")
    if any(
        ord(c) < 32 and c not in "\r\n\t" or c in "\x7f\x85\u2028\u2029" for c in text
    ):
        raise ValueError("Unsupported control character")
    return raw, stat.S_IMODE(info.st_mode)


def validate(path, text):
    if len(text.encode()) > LIMIT:
        raise ValueError("Candidate exceeds size limit")
    if path.suffix == ".py":
        compile(text, str(path), "exec", dont_inherit=True)
    elif path.suffix == ".json":
        json.loads(text)
    elif path.suffix == ".toml":
        tomllib.loads(text)


def replace(path, expected, new):
    original, mode = expected
    if original == new:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            temp.chmod(mode & 0o777)
            if snapshot(path) != expected:
                raise ValueError("File changed during review")
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def apply(path, expected, new, state):
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if state.is_symlink() or state.stat().st_mode & 0o077:
        raise ValueError("Backup directory must be private")
    folder = Path(tempfile.mkdtemp(dir=state))
    (folder / "original").write_bytes(expected[0])
    (folder / "metadata").write_text(
        json.dumps(
            {
                "path": str(path.resolve()),
                "after": hashlib.sha256(new).hexdigest(),
                "before": hashlib.sha256(expected[0]).hexdigest(),
            }
        )
    )
    print("Recovery ID:", folder.name, flush=True)
    replace(path, expected, new)


def undo(state, key):
    if (
        not key.startswith("tmp")
        or not key.isascii()
        or not key.replace("_", "").isalnum()
    ):
        raise ValueError("Invalid recovery ID")
    folder = state / key
    meta = json.loads((folder / "metadata").read_text())
    path = Path(meta["path"])
    current = snapshot(path)
    old = (folder / "original").read_bytes()
    if (
        hashlib.sha256(current[0]).hexdigest() != meta["after"]
        or hashlib.sha256(old).hexdigest() != meta["before"]
    ):
        raise ValueError("File or backup changed. Restore manually.")
    replace(path, current, old)
    print("Restored", ascii(str(path)))


def discover():
    def git(*args):
        return subprocess.check_output(["git", *args], timeout=15)

    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel")[:-1]))
    names = git("ls-files", "--unmerged", "--full-name", "-z", ":/").split(b"\0")
    return list(
        dict.fromkeys(root / os.fsdecode(n.split(b"\t", 1)[1]) for n in names if n)
    )


def review(path, args, state):
    expected = snapshot(path)
    source = expected[0].decode()
    blocks = parse(source.splitlines(True))
    if not blocks:
        if args.all:
            raise ValueError("Unmerged index entry without markers. Inspect manually.")
        print("No conflicts found.")
        return
    if len(blocks) > 100:
        raise ValueError("More than 100 conflicts in file")
    candidate = resolve(source, args.model, choice=args.choose)
    validate(path, candidate)
    print(f"{str(path)!a} · {len(blocks)} conflict(s)")
    for line in difflib.unified_diff(
        source.splitlines(),
        candidate.splitlines(),
        "original",
        "candidate",
        lineterm="",
    ):
        print(
            "".join(c if c.isprintable() or c == "\t" else ascii(c)[1:-1] for c in line)
        )
    data = candidate.encode()
    if args.out:
        with args.out.open("xb") as f:
            f.write(data)
    if args.apply:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise ValueError("Interactive terminal required")
        if input("Type apply to replace this file only: ") == "apply":
            apply(path, expected, data, state)
        else:
            raise ValueError("Skipped by reviewer")


def main():
    p = argparse.ArgumentParser(
        description="Preview Git conflict resolutions. No staging or commits."
    )
    p.add_argument("files", type=Path, nargs="*")
    p.add_argument("--all", action="store_true", help="Discover unresolved Git files")
    p.add_argument("--undo", metavar="ID", help="Recover one reviewed file")
    method = p.add_mutually_exclusive_group()
    method.add_argument("--model", help="Local Ollama model tag")
    method.add_argument(
        "--choose", choices=["ours", "theirs"], help="Fallback for ambiguous blocks"
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path, help="Save a new candidate file")
    mode.add_argument(
        "--apply", action="store_true", help="Review and confirm each replacement"
    )
    args = p.parse_args()
    state = Path.home() / ".merge-lens"
    errors = (
        OSError,
        ValueError,
        SyntaxError,
        TypeError,
        KeyError,
        AttributeError,
        RecursionError,
        http.client.HTTPException,
        subprocess.SubprocessError,
    )
    try:
        if args.undo:
            if (
                args.files
                or args.all
                or args.model
                or args.choose
                or args.apply
                or args.out
            ):
                p.error("--undo must be used alone")
            undo(state, args.undo)
            return 0
        if args.all == bool(args.files) or (args.out and len(args.files) != 1):
            p.error("Supply paths or --all. --out requires one explicit file.")
        files = discover() if args.all else args.files
        if not files:
            print("No unmerged Git files.")
        failed = 0
        for path in files:
            try:
                review(path, args, state)
            except errors as exc:
                print(ascii(str(path)), ascii(str(exc)), file=sys.stderr)
                failed += 1
        return int(bool(failed))
    except errors as exc:
        print(ascii(str(exc)), file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        return 130
