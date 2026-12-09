# SIMPLE Language Support for VS Code

This is the first editor-support prototype for SIMPLE v1.9.2. It provides:

- `.simple` file recognition and basic TextMate syntax highlighting.
- Live highlighting of recognized SIMPLE keywords, built-ins, and declared names in green.
- Red highlighting and a diagnostic for likely misspellings.
- A green inline correction suggestion and a Quick Fix action.
- A minimum typo-match confidence threshold of `0.60`.

The extension is deliberately conservative: it does not mark every unknown identifier as wrong, because user-defined names and incomplete code are valid while someone is typing. It currently checks likely command names and function calls against the language keyword/built-in registry mirrored from `simple.py` plus declarations in the open document. A future language-server milestone should load these definitions directly from the SIMPLE implementation to eliminate registry duplication and provide full parser-aware analysis.

## Install in a development workspace

1. Open this folder in VS Code: `editor_support/vscode-simple`.
2. Press `F5` to launch an Extension Development Host.
3. Open a `.simple` file in that window and start typing.

For a packaged extension, install the VS Code Extension Manager (`vsce`) and run `vsce package` from this directory.

## Tests

From this directory, run:

```bash
node --test test/analyzer.test.js
```

## Color behavior

- Recognized language words and known names: green (`#35A853`).
- Likely incorrect command/function names: red (`#E53935`).
- Suggested correction text: green (`#35A853`).
- Similarity below `0.60`: no typo highlight.

The extension never edits source automatically. A correction is applied only when the programmer selects the Quick Fix.
