"""Replay historical two-parent Python conflicts in a disposable bare clone."""

import argparse
import ast
import subprocess
from pathlib import Path

from merge_lens.core import parse, resolve


def run(repo, model, limit):
    def git(*args, strict=True):
        return subprocess.run(
            ["git", "--git-dir", str(repo), *args],
            check=strict,
            stdout=subprocess.PIPE,
            timeout=30,
        ).stdout.decode()

    if git("rev-parse", "--is-bare-repository").strip() != "true":
        raise ValueError("Use a disposable bare clone")
    print("HEAD", git("rev-parse", "HEAD").strip())
    total = passed = 0
    for row in git(
        "rev-list", "--parents", "--merges", "--max-parents=2", "HEAD"
    ).splitlines():
        commit, a, b = row.split()
        tree, *entries = git(
            "merge-tree", "--write-tree", "--name-only", a, b, strict=False
        ).splitlines()
        for path in entries:
            if not path:
                break
            if not path.endswith(".py"):
                continue
            try:
                source = git("show", tree + ":" + path)
                target = git("show", commit + ":" + path)
                blocks = parse(source.splitlines(True))
                if len(blocks) != 1 or blocks[0][1] - blocks[0][0] > 24:
                    continue
                goal = ast.dump(ast.parse(target))
            except (ValueError, SyntaxError, subprocess.CalledProcessError):
                continue
            total += 1
            try:
                result = resolve(source, model)
                ok = ast.dump(ast.parse(result)) == goal
                passed += int(ok)
                outcome = "match" if ok else "different"
            except (ValueError, SyntaxError, OSError, KeyError, TypeError) as exc:
                outcome = type(exc).__name__
            print(commit, path, outcome, flush=True)
            if total >= limit:
                break
        if total >= limit:
            break
    print(f"{passed}/{total} full-file reference ASTs matched")
    return int(total < limit or passed != total)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--model", default="qwen2.5-coder:1.5b")
    p.add_argument("--limit", type=int, default=5)
    args = p.parse_args()
    raise SystemExit(run(args.repo, args.model, args.limit))
