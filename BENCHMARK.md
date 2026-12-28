# Local model smoke test

Ran the bundled benchmark on Linux CPU with the release candidate prompt, temperature 0 and an 8192-token context. Each cell reports whether the generated Python syntax tree matched the reference. Each model ran once per case.

| Model | Timeout + retries | Mapping | Arithmetic |
| --- | --- | --- | --- |
| qwen2.5-coder:1.5b | Pass | Pass | Pass |
| qwen2.5-coder:3b | Lost timeout increase | Pass | Lost multiplier increase |

Both failures produced valid Python that kept only one side. Check each branch’s intended behavior and run tests before accepting a diff. These three small synthetic cases do not establish which model will work better on other repositories.

Reproduce with a local Ollama server and both tags installed.

~~~sh
python benchmark.py qwen2.5-coder:1.5b
python benchmark.py qwen2.5-coder:3b
~~~

A nonzero exit indicates a mismatch or request failure. The benchmark never executes generated code.

## Historical merge replay

Qwen2.5-Coder 1.5B matched **one of five** historical file resolutions from [Pallets Click](https://github.com/pallets/click) in a single CPU run. This small sample uses the first five eligible Python files from two-parent merges with one conflict block of at most 24 lines. Two files came from the same merge.

~~~text
HEAD fb0a8e1a6283e5267478120a6cc0a01909fff3b0
1ca1cea0f034f370bb6d95cfc9096031d017125a src/click/_compat.py different
3a40e43e8f61761cb7bd4f3e27ae3060690a84eb tests/test_shell_completion.py different
c9b96fe08de11f37d49e49f2de08a303bd0426ef src/click/core.py match
99015e1456b6952054fda8312b40ea646737168d src/click/exceptions.py different
99015e1456b6952054fda8312b40ea646737168d src/click/parser.py different
1/5 full-file reference ASTs matched
~~~

Compare full-file Python syntax trees without executing the code. A difference can include a maintainer's extra edits or an equivalent alternative. A match does not establish behavioral correctness. Results depend on model, Git version and traversal order. Always review suggestions.

Use a disposable clone because Git writes temporary merge objects. Start a local Ollama server with cloud features disabled and pull qwen2.5-coder:1.5b first.

~~~sh
git clone --bare https://github.com/pallets/click.git click.git
git --git-dir=click.git update-ref --no-deref HEAD fb0a8e1a6283e5267478120a6cc0a01909fff3b0
python replay.py click.git --limit 5
~~~

The command returns a nonzero status for any mismatch. No upstream source is bundled.
