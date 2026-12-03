# SIMPLE v1.5

SIMPLE is a beginner-oriented programming language with two complementary styles:
- Natural-English statements such as `show`, `add ... to`, and `insert ... at ... in`.
- Compact expressions and methods such as `x += 1`, `items.append(5)`, and `items[0]`.

Version 1.5 expands the stack VM with native instructions for collection updates, collection methods, and built-in functions. It also validates bytecode before execution and adds a bytecode disassembler for learning and debugging.

## Run in GitHub Codespaces

```bash
python3 simple.py examples/demo.simple
```

## Compile and run bytecode

```bash
python3 simple.py compile examples/demo.simple
python3 simple.py run examples/demo.sbc
```

## Inspect compiled bytecode

```bash
python3 simple.py disassemble examples/demo.sbc
```

The disassembler prints each instruction's index, source line (when available), opcode, and operand. This is useful for seeing how SIMPLE source becomes VM instructions.

## Modules

A module is another `.simple` file. Imports create a separate namespace:

```simple
import math
show math.pi
show call math.square(5)
```

Aliases are supported:

```simple
import math as m
show m.pi
show call m.square(5)
```

Module variables and functions do not leak into the importing program's global variables. Nested imports are accessible through their module namespace, e.g. `outer.inner.value`. Circular imports can see the partially initialized module namespace; avoid relying on values that have not yet been initialized.

## Collections

Natural-English list operations:

```simple
let numbers = [10, 20, 30]
add 40 to numbers
insert 15 at 1 in numbers
remove 20 from numbers
show contains(numbers, 15)
show index_of(numbers, 15)
```

Compact list methods:

```simple
numbers.append(40)
numbers.insert(1, 15)
numbers.remove(20)
show numbers.index(15)
show numbers.contains(15)
```

Dictionaries:

```simple
let student = {"name": "Ali", "score": 90}
set student["score"] to 99
show student["score"]
student.set("grade", "A")
show student.get("grade")
remove "name" from student
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Bytecode compatibility

SIMPLE v1.5 uses bytecode version 6. Recompile `.simple` source files compiled with earlier versions before running them with v1.5.

## Current implementation note

Collection mutation statements, collection methods, and built-in functions now compile to dedicated VM instructions. Some advanced statements, including file operations and exception-handling blocks, still use the VM's AST compatibility path while native VM coverage continues to grow.
