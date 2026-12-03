# SIMPLE v1.0 compiler prototype

SIMPLE now has an interpreter and a portable bytecode compiler.

## Run source directly

```bash
python3 simple.py examples/demo.simple
```

## Compile a SIMPLE program

```bash
python3 simple.py compile examples/demo.simple
```

This creates `examples/demo.sbc`.

Choose an output filename if desired:

```bash
python3 simple.py compile examples/demo.simple build/demo.sbc
```

## Run compiled bytecode

```bash
python3 simple.py run examples/demo.sbc
```

## What is this compiler?

The compiler checks and parses SIMPLE source, then emits a versioned `.sbc`
portable bytecode file. The bytecode stores validated SIMPLE syntax-tree
instructions in a JSON container. The SIMPLE runtime loads those instructions
and executes them.

This is an early portable bytecode compiler, **not yet a native machine-code
compiler**. It does not produce `.exe` files. A future compiler milestone can
add a stack-based virtual machine and native-code backends.

## Existing features

The compiler supports the language constructs already implemented in the
v0.9 interpreter, including functions, conditions, loops, lists, dictionaries,
modules, file operations, built-ins, and try/except.

Module imports are resolved at runtime relative to the compiled `.sbc` file.
Keep imported `.simple` module files beside the compiled program (or in the
same relative folder structure).

## Codespaces setup

```bash
unzip SIMPLE_v1_0_Codespaces.zip -d simple_v1_0
cp simple_v1_0/simple.py simple.py
cp simple_v1_0/examples/demo.simple examples/demo.simple
cp simple_v1_0/examples/greetings.simple examples/greetings.simple
```

Compile and run:

```bash
python3 simple.py compile examples/demo.simple
python3 simple.py run examples/demo.sbc
```
