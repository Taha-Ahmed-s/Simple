# SIMPLE automated testing workflow

This project has one command for the automated checks:

```bash
bash scripts/test-all.sh
```

The script runs:

1. The complete Python unit-test suite in `tests/`.
2. The SIMPLE VS Code analyzer tests in `editor_support/vscode-simple/test/`.
3. JavaScript syntax checks for the analyzer and VS Code extension.
4. JSON validation for the extension manifest, language configuration, and TextMate grammar.
5. A compatibility check that the compiler still reports bytecode version 11.

The script stops immediately if any check fails and prints `ALL AUTOMATED CHECKS PASSED` only when every check succeeds.

## Requirements

- Python 3.14 (the project test suite uses Python's standard library).
- Node.js 22 or newer.
- The VS Code prototype must be present at `editor_support/vscode-simple/`.

## GitHub Actions

`.github/workflows/test.yml` runs the same script automatically on pushes and pull requests targeting `main`. It can also be started manually from the repository's Actions tab using **Run workflow**.

## What this workflow does not test

The workflow tests the analyzer logic and validates the extension's JavaScript and JSON files. It does not launch the graphical VS Code Extension Development Host or verify actual on-screen colors. That still requires a manual editor test (open the extension folder in VS Code, press F5, and type in a `.simple` file).
