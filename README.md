# SIMPLE v1.6

SIMPLE is a beginner-friendly programming language with both natural-English and compact syntax.

## New in v1.6: interactive input

```simple
ask user for name with "What is your name? "
ask number for age with "How old are you? "
show "Hello, " + name
show age + 1
```

- `ask user` stores the response as text.
- `ask number` accepts whole numbers and decimals. Whole-number input is stored as an integer.
- Invalid numeric input raises a clear SIMPLE error instead of silently storing text.
- The compiler emits a native `INPUT` bytecode instruction; the VM validates its operand and executes it directly.

## Run in GitHub Codespaces

```bash
python3 simple.py examples/input_demo.simple
python3 simple.py examples/storefront.simple
```

## Compile and run the storefront with the VM

```bash
python3 simple.py compile examples/storefront.simple
python3 simple.py run examples/storefront.sbc
```

## Disassemble bytecode

```bash
python3 simple.py disassemble examples/storefront.sbc
```

## Run v1.6 input regression tests

```bash
python3 -m unittest discover -s tests -v
```

Bytecode format version: 7.
