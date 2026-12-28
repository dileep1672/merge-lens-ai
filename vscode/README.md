# Merge Lens Preview

Install the Merge Lens Python CLI on Linux. In VS Code select **Extensions → Install from VSIX**, then set **Merge Lens › Executable** in user settings to the absolute path printed by `which merge-lens`.

Open a saved conflicted file in a trusted local workspace. Run **Merge Lens: Preview Conflict Resolution** from the command palette. Select a local Ollama suggestion or choose an offline side for ambiguous edits. Inspect the original alongside an unsaved candidate. The extension never applies, stages or commits edits. Close the candidate without saving to discard it.

Use a trusted local Ollama instance with cloud features disabled. Avoid sensitive files. VS Code may retain unsaved editor content in backups.
