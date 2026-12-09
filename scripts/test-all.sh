#!/usr/bin/env bash
# Run the complete automated test workflow for SIMPLE and its VS Code prototype.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON:-python3}"
NODE_BIN="${NODE:-node}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "ERROR: Python executable '$PYTHON_BIN' was not found." >&2
    exit 1
fi
if ! command -v "$NODE_BIN" >/dev/null 2>&1; then
    echo "ERROR: Node.js executable '$NODE_BIN' was not found." >&2
    exit 1
fi

printf '\n== Environment ==\n'
"$PYTHON_BIN" --version
"$NODE_BIN" --version

printf '\n== SIMPLE Python test suite ==\n'
"$PYTHON_BIN" -m unittest discover -s tests -v

printf '\n== SIMPLE VS Code analyzer tests ==\n'
"$NODE_BIN" --test editor_support/vscode-simple/test/*.test.js

printf '\n== JavaScript syntax checks ==\n'
"$NODE_BIN" --check editor_support/vscode-simple/analyzer.js
"$NODE_BIN" --check editor_support/vscode-simple/extension.js

printf '\n== Extension manifest and grammar JSON checks ==\n'
"$NODE_BIN" - <<'NODE'
const fs = require('node:fs');
const paths = [
  'editor_support/vscode-simple/package.json',
  'editor_support/vscode-simple/language-configuration.json',
  'editor_support/vscode-simple/syntaxes/simple.tmLanguage.json',
];
for (const path of paths) {
  JSON.parse(fs.readFileSync(path, 'utf8'));
  process.stdout.write(`OK ${path}\n`);
}
NODE

printf '\n== Bytecode compatibility check ==\n'
"$PYTHON_BIN" - <<'PY'
import simple
expected = 11
actual = getattr(simple, "BYTECODE_VERSION", None)
if actual != expected:
    raise SystemExit(f"Expected bytecode version {expected}, found {actual!r}")
print(f"OK bytecode version {actual}")
PY

printf '\nALL AUTOMATED CHECKS PASSED\n'
