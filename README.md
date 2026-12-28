# Merge Lens

**Review Git merge conflicts locally · Python 3.11+ · Linux · 0.2.0rc2**

One branch increases a timeout. Another adds retries. Taking either side loses an edit. Merge Lens compares the branches, shows a proposed diff and lets you decide which files to change. It never stages, commits or runs generated code.

## Try it

~~~sh
git clone https://github.com/dileep1672/merge-lens-ai.git
cd merge-lens-ai
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
merge-lens example.txt --choose ours
~~~

The offline preview keeps the new timeout. To try combining both edits, start [Ollama](https://ollama.com/) locally with cloud features disabled, then run:

~~~sh
ollama pull qwen2.5-coder:1.5b
merge-lens example.txt --model qwen2.5-coder:1.5b --out candidate.py
~~~

Compare the suggestion against this target. Even syntactically valid code can drop a change.

~~~python
def fetch(url):
    return get(url, timeout=10, retries=3)
~~~

## Review a real merge

From the conflicted repository, with the virtual environment active:

~~~sh
merge-lens --all
merge-lens --all --model qwen2.5-coder:1.5b
merge-lens src/client.py src/config.json --model qwen2.5-coder:1.5b --apply
git diff
~~~

- **Discovery** reads unmerged paths from the Git index. Resolve rename, delete, binary and markerless conflicts manually. Paths can also be supplied directly.
- **Resolution** keeps matching sides and uses the changed side when the other equals the diff3 ancestor. Ambiguous blocks require a model or an explicit fallback of `--choose ours` or `--choose theirs`. These refer to the upper and lower blocks, including during rebase.
- **Validation** checks marker structure, model output and candidate syntax for Python, JSON and TOML based on the input extension. Other formats receive structural checks only. Run your own tests before staging.
- **Write policy** defaults to a diff. Use `--out` with one input for a new review file. With `--apply`, inspect each fresh diff and type `apply` to accept it. Changes are independent per file. A later failure leaves prior accepted edits in place.
- **Recovery** uses `merge-lens --undo ID` with the printed recovery ID. If the content changed again, compare it manually with `~/.merge-lens/ID/original`. Backups contain plaintext source and persist until you remove them.
- **Exit codes** are 0 for success, 1 for skipped or failed files, 2 for command or recovery errors, and 130 for interrupted review.

## Trust boundaries

Use a trusted checkout and a private home directory. Files must be single-link UTF-8 regular files up to 2 MiB with standard seven-character Git markers. Nested markers are unsupported. A file can contain up to 100 conflicts. Temporary files are replaced atomically after a stale-content check. Avoid concurrent writers. Ownership, ACLs and extended attributes are not preserved.

The optional model receives each ambiguous block and up to three context lines on either side via 127.0.0.1:11434. Use a trusted local model and set OLLAMA_NO_CLOUD=1 on the server. Common credential patterns trigger refusal, but detection is incomplete. Avoid sensitive inputs. Review suggestions for prompt injection, deleted behavior and unexpected dependencies. Diffs may expose source in terminal logs.

## Verification

~~~sh
python -m unittest -v
python benchmark.py qwen2.5-coder:1.5b
~~~

The offline suite creates a temporary Git repository and checks a two-file diff3 merge, staging preservation, recovery and failure cases. The optional benchmark compares three synthetic Python suggestions with reference syntax trees without executing them. These cases cannot estimate accuracy on a real codebase.

## Resolution workflow

~~~mermaid
flowchart LR
  A[Git index] --> B[Parse conflict blocks]
  B --> C{Unambiguous?}
  C -->|Yes| D[Validate candidate]
  C -->|No| E[Local model or manual choice]
  E --> D
  D --> F[Review diff]
  F -->|Approved| G[Backup and replace]
  F -->|Rejected| H[Keep original]
~~~

[Read the model comparison](BENCHMARK.md) for examples of lost edits and the limits of syntax checks.

## Release candidate and editor preview

[Watch the 21-second demo](https://dileep1672.github.io/#demo) · [Download RC2](https://github.com/dileep1672/merge-lens-ai/releases/tag/v0.2.0-rc.2) · [VS Code setup](vscode/README.md)

Download the wheel and VSIX from the release. In a Python 3.11+ virtual environment run the following from your download directory.

~~~sh
python -m pip install ./dileep_merge_lens-0.2.0rc2-py3-none-any.whl
which merge-lens
code --install-extension ./merge-lens-preview-0.2.0.vsix
~~~

Set the VS Code user setting `mergeLens.executable` to the printed absolute path. Open a saved file with conflict markers and run **Merge Lens: Preview Conflict Resolution**. The right pane is an unsaved document.

In a [historical replay](BENCHMARK.md#historical-merge-replay), only one of five suggestions matched the final file's syntax tree. Use this prerelease for supervised review. Run your tests before accepting any edit.
