# SIMPLE v1.2

SIMPLE is an experimental programming language with both controlled natural-English syntax and compact syntax. This release advances the stack-based virtual machine.

## What's new in v1.2

- Function definitions are registered by the VM with `DEFINE_FUNCTION`.
- Function calls use `CALL` and function returns use `RETURN`.
- Recursive calls are supported.
- Function calls can be used inside expressions, such as `show call double(21)`.
- Function calls check argument counts.
- Function calls use a separate local variable scope; changes to local variables do not overwrite the caller's variables.
- Bytecode format is version 3. Recompile old `.sbc` files with this version.

## Still transitional

`for-each`, imports, file operations, list mutation, try/except, and some other advanced constructs still use the AST compatibility interpreter. This is a hybrid VM, not yet a fully native implementation of every SIMPLE feature. Functions and their normal control flow compile to VM instructions.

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

Extract this ZIP, then copy `SIMPLE_v1_2/simple.py` over your project's `simple.py`. Copy the new `examples/demo.simple` and `tests` folder as well. Recompile source programs because v1.2 uses bytecode format version 3.
