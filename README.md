# SIMPLE v1.4

SIMPLE is a beginner-oriented programming language with two complementary styles:
- Natural-English statements such as `show`, `add ... to`, and `insert ... at ... in`.
- Compact expressions and methods such as `x += 1`, `items.append(5)`, and `items[0]`.

Version 1.4 adds isolated module namespaces, import aliases, module caching, nested imports, collection methods, list search, and improved source diagnostics. The existing stack VM remains in place; operations not yet implemented as dedicated VM instructions use the VM's AST compatibility path.

## Run in GitHub Codespaces

```bash
python3 simple.py examples/demo.simple
```

## Compile and run bytecode

```bash
python3 simple.py compile examples/demo.simple
python3 simple.py run examples/demo.sbc
```

The compiler creates `examples/demo.sbc`. Bytecode version 5 stores the original source path so relative imports can resolve from the source directory when that source is still available. If it is not available, imports resolve relative to the bytecode file.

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

## Compatibility note

SIMPLE v1.4 uses bytecode version 5. Recompile `.simple` source files created with older SIMPLE versions before running them with this version.
