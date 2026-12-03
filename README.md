# SIMPLE v1.1 — Stack-Based Virtual Machine

This release introduces a real stack-based bytecode execution engine while preserving the v1.0 language features.

## Requirements
- Python 3.10 or newer
- No third-party packages required

## Run source directly
```bash
python3 simple.py examples/demo.simple
```

## Compile to bytecode
```bash
python3 simple.py compile examples/demo.simple
```
This creates `examples/demo.sbc`.

## Run compiled bytecode
```bash
python3 simple.py run examples/demo.sbc
```

## What runs as VM instructions?
The compiler currently emits stack instructions for:
- constants and variable loads/stores
- typed variable declarations
- arithmetic, comparisons, unary operations
- list and dictionary literals
- indexing and length
- printing
- if/else and while control flow
- jumps and conditional jumps

Example bytecode:
```text
PUSH_CONST 10
STORE x
PUSH_CONST 20
STORE y
LOAD x
LOAD y
BINARY +
PRINT
HALT
```

## Compatibility during migration
Some advanced statements (including function definitions/calls, for-each loops, imports, file operations, list mutations, and try/except) still execute through the existing AST interpreter compatibility path. This keeps existing SIMPLE programs working while those features are migrated to native VM instructions in later releases.

The VM bytecode format is version 2. Recompile older `.sbc` files using this version of `simple.py`.

## Suggested workflow
```bash
python3 simple.py compile examples/demo.simple
python3 simple.py run examples/demo.sbc
```
