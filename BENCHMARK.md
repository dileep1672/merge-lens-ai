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
