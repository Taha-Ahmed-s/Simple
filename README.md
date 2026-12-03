# SIMPLE v1.3

SIMPLE is an experimental programming language with both controlled natural-English syntax and compact syntax. Version 1.3 expands the stack-based virtual machine with native collection loops and loop control.

## What's new in v1.3

- `for each item in items:` and compact `for item in items:` compile to native `ITER_START` and `ITER_NEXT` VM instructions.
- Native `break` and `continue` work in `for-each` and `while` loops.
- Nested `for-each` loops are supported.
- A loop variable's previous value and declared type are restored when the loop ends or is exited with `break`.
- Lists and text values can be iterated; iteration uses a snapshot of the collection at loop start.
- Runtime VM errors include the source line number when available.
- The previous v1.2 function, recursion, arithmetic, conditionals, collections, and compatibility features are retained.
- Bytecode format is version 4. Recompile `.simple` files; older `.sbc` files are not compatible.

## Example

```simple
for each number in [10, 20, 30, 40]:
    if number == 20:
        continue
    end if
    if number == 40:
        break
    end if
    show number
end for
```

Output:

```text
10
30
```

## Run in GitHub Codespaces

```bash
python3 simple.py examples/demo.simple
```

## Compile and run

```bash
python3 simple.py compile examples/demo.simple
python3 simple.py run examples/demo.sbc
```

## Run tests

```bash
python3 -m unittest discover -s tests
```

## Install into an existing `/workspaces/Simple` project

Extract this ZIP, then copy `SIMPLE_v1_3/simple.py` over your project's `simple.py`. Copy the included `examples/demo.simple` and `tests` folder as well. Recompile your source programs because v1.3 uses bytecode format version 4.

## Transitional architecture note

Native `for-each`, `break`, and `continue` now execute in the stack VM. Some other features—such as imports, file operations, list mutation, and try/except—still use the AST compatibility interpreter. SIMPLE remains a hybrid VM while more features are migrated incrementally.
