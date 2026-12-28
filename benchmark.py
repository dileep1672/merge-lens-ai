"""Small, reproducible smoke benchmark with synthetic inputs."""

import argparse
import ast
import time

from merge_lens.core import resolve

CASES = [
    (
        "timeout",
        "get(url, timeout=5)",
        "get(url, timeout=10)",
        "get(url, timeout=5, retries=3)",
        "get(url, timeout=10, retries=3)",
    ),
    ("mapping", "dict(a=1, b=2)", "dict(a=3, b=2)", "dict(a=1, b=4)", "dict(a=3, b=4)"),
    ("arithmetic", "x * 2 + 1", "x * 3 + 1", "x * 2 + 5", "x * 3 + 5"),
]


def run(model):
    passed = 0
    for name, base, left, right, target in CASES:
        source = f"def f(x, url):\n<<<<<<< HEAD\n    return {left}\n||||||| ancestor\n    return {base}\n=======\n    return {right}\n>>>>>>> feature\n"
        start = time.monotonic()
        try:
            result = resolve(source, model)
            goal = f"def f(x, url):\n    return {target}\n"
            ok = ast.dump(ast.parse(result)) == ast.dump(ast.parse(goal))
            passed += int(ok)
            print(
                name,
                "match" if ok else "different",
                round(time.monotonic() - start, 2),
                "s",
                ascii(result),
            )
        except (SyntaxError, ValueError, OSError, KeyError, TypeError) as e:
            print(name, ascii(str(e)))
    print(f"{passed}/{len(CASES)} reference ASTs matched")
    return int(passed != len(CASES))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    raise SystemExit(run(parser.parse_args().model))
