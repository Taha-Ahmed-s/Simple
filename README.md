# SIMPLE v0.1

A beginner-friendly prototype of the SIMPLE programming language. The interpreter is written in Python, but its tokenizer, parser, AST and execution rules are implemented in this project rather than delegated to another language framework.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer

## Run on Windows

1. Install Python from https://www.python.org/downloads/
2. During installation, check **Add Python to PATH**.
3. Extract this ZIP file.
4. Open the extracted `simple_v0_1` folder in File Explorer.
5. Click the address bar, type `cmd`, and press Enter.
6. Run:

   `python simple.py examples\hello.simple`

If `python` is not recognized, try:

   `py simple.py examples\hello.simple`

## Try your own program

Create a file named `my_program.simple` and write:

```simple
set number to 10
increase number by 5

if number is greater than 10:
    show "SIMPLE is running!"
    show number
```

Run it:

`python simple.py my_program.simple`

Expected output:

```text
SIMPLE is running!
15
```

## Supported in v0.1

- Variables: `set x to 10`, `let x = 10`
- Arithmetic: `+`, `-`, `*`, `/`, `%`
- English arithmetic: `x plus 2`, `x minus 2`, `x times 2`, `x divided by 2`
- Changes: `increase x by 1`, `decrease x by 1`, `x++`, `x--`, `x += 2`
- Output: `show x`, `show(x)`
- Conditions: `if x is greater than 5:`, `if (x > 5):`
- Loops: `repeat until x is greater than 5:`
- Lists: `[1, 2, 3]` (currently usable as values)
- Comments beginning with `#`

## Current limitations

This is an early v0.1 prototype, not yet a production language. It does not yet support user-defined functions, `else`, imports, classes, static types, AI operations, or a bytecode compiler. Error messages and grammar will improve as the parser evolves.

## Project layout

- `simple.py` — tokenizer, parser, AST and interpreter
- `examples/hello.simple` — example program
