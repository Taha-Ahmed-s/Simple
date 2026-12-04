# Changelog

## SIMPLE v1.6
- Added `ask user for name with "..."` for text input.
- Added `ask number for age with "..."` for numeric input.
- Added validation for prompt type and numeric input; whole numbers remain integers.
- Added interpreter execution for input statements.
- Added native `INPUT` stack-VM instruction.
- Added bytecode operand validation for `INPUT`.
- Bumped bytecode format version from 6 to 7.
- Added input demo and interactive storefront example.


## SIMPLE v1.5

- Added native VM instructions for dictionary index assignment (`SET_INDEX`).
- Added native VM instructions for natural-English list operations (`LIST_OPERATION`).
- Added native VM instructions for list and dictionary methods (`METHOD_CALL`).
- Added native VM instructions for built-in functions (`BUILTIN`).
- Added `POP` for discarding unused expression results.
- Added bytecode validation for instruction names, method/built-in call operands, and jump targets.
- Added `disassemble` command to inspect compiled instructions and source-line metadata.
- Bumped bytecode version from 5 to 6; older bytecode must be recompiled.
- Expanded regression tests for native VM execution, bytecode validation, and disassembly.

## SIMPLE v1.4

- Added `import module as alias`.
- Imported modules execute in isolated namespaces.
- Added shared module caching and circular-import-safe partial module registration.
- Added native VM opcodes for module imports and member loads, plus qualified module function calls.
- Added nested module access and source-relative nested imports.
- Added natural-English list insertion.
- Added dictionary key removal through `remove key from dictionary`.
- Added `index_of(collection, value)`.
- Added compact list methods: `append`, `insert`, `remove`, `index`, `index_of`, `contains`.
- Added compact dictionary methods: `set`, `get`, `remove`, `contains`, `keys`, `values`.
- Added compact method calls as standalone statements.
- Added source path metadata to compiled bytecode and bumped bytecode version to 5.
- Added file-and-line context to interpreter runtime errors.
- Preserved the stack VM and AST compatibility path.
