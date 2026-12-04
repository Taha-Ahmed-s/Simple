# SIMPLE v1.7

SIMPLE is a beginner-friendly programming language with natural-English and compact syntax, a compiler, and a stack virtual machine.

## What's new in v1.7

- Numeric input can have an inclusive minimum and maximum.
- Invalid numeric text is reported and prompts again instead of terminating the program.
- Out-of-range values are reported and prompts again.
- Whole-number input remains an integer; decimal input remains a float.
- Numeric input rejects non-finite values such as `nan` and `inf`.
- Range expressions are evaluated once before input begins.
- The compiler emits a native `INPUT` instruction with range metadata.
- Bytecode version is now 8. Recompile `.simple` source files; old v7 `.sbc` files are not compatible.

## New syntax

```simple
ask number for age between 1 and 120 with "Enter your age: "
show age
```

The minimum and maximum are inclusive. If the user enters invalid text or a number outside the range, SIMPLE displays an explanation and asks again.

Unbounded input remains supported:

```simple
ask user for name with "What is your name? "
ask number for quantity with "How many? "
```

`between` is currently supported for numeric input only.

## Run in GitHub Codespaces

From the project directory, unzip the downloaded package, then copy the files into your repository:

```bash
unzip SIMPLE_v1_7.zip
cp SIMPLE_v1_7_package/simple.py simple.py
cp -r SIMPLE_v1_7_package/examples/. examples/
cp -r SIMPLE_v1_7_package/tests/. tests/
```

Run the example with the interpreter:

```bash
python3 simple.py examples/validated_input.simple
```

Compile and run it with the VM:

```bash
python3 simple.py compile examples/validated_input.simple
python3 simple.py run examples/validated_input.sbc
```

Inspect its bytecode:

```bash
python3 simple.py disassemble examples/validated_input.sbc
```

Run the complete test suite:

```bash
python3 -m unittest discover -s tests -v
```

## Test result

The package's test suite was run locally: **41 tests passed**.
