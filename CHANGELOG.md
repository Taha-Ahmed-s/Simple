# Changelog


## SIMPLE v1.9.1 — Reliability

- Standardized runtime error locations across the interpreter and stack VM.
- Improved consistency between interpreter and VM error messages.
- Expanded interpreter/VM output parity tests.
- Added parity tests for nested functions, variable scope, and recursion.
- Expanded module and import behavior tests.
- Added list and dictionary operation parity tests.
- Added arithmetic and string operation parity tests.
- Added input, numeric range validation, and custom validation function parity tests.
- Preserved the single-file simple.py architecture.
- Preserved bytecode version 11.
- Verified the full test suite: 116 tests passed.


## SIMPLE v1.9.0 — Project organization

- Kept the language implementation in the single `simple.py` file.
- Organized examples under `example/`.
- Organized automated tests under `test/`.
- Updated the project README to document the current layout and commands.
- Preserved SIMPLE language behavior and bytecode version 11.

## v1.8.4

- Fixed English comparison parsing when a numeric value follows `less than` or `greater than`.
- Fixed `less than or equal to` and `greater than or equal to` token consumption.
- Added parser regression tests for all four comparison phrases.
- Updated current-bytecode tests to reference `BYTECODE_VERSION`.
- Repaired the incomplete `examples/store.simple` demonstration.



## SIMPLE v1.7.4

- Added `define validation ... end validation` declarations.
- Added automatic validation and retry for text, number, and choice input.
- Added custom validation failure messages using `otherwise show`.
- Validation functions must accept one argument and return a Boolean.
- Ordinary functions cannot be attached as input validators.
- Input variables are assigned only after validation succeeds.
- Added `do: ... while condition ... end do` loops.
- Added interpreter and compiled VM support through the shared AST execution path for the new constructs.
- Preserved existing `while`, `for each`, and `repeat until` loops.
- Bumped bytecode version from 10 to 11 for the expanded AST/bytecode contract.


## SIMPLE v1.7.3

- Added Natural English choice input: `ask choice for NAME from [OPTIONS] with PROMPT`.
- Displays options as a numbered menu.
- Returns the selected option's text, not its numeric position.
- Rejects invalid input and redisplays the menu until a valid selection is made.
- Validates that choices are a non-empty list of non-empty text values.
- Added native stack VM support for choice input.
- Increased bytecode version from 9 to 10 and validated choice metadata.
- Preserved required text input and bounded numeric input.


## SIMPLE v1.7.2

- Added the Natural English `required` modifier for `ask user` input.
- Empty and whitespace-only answers are rejected and retried.
- Accepted text is preserved exactly; whitespace is checked only for emptiness.
- Required text input works in both the interpreter and native stack VM.
- Bytecode version increased to 9 for the expanded `INPUT` operand.
- Bytecode validation rejects malformed required-input metadata and required numeric input.
- Preserved optional text input and existing numeric range validation.


## SIMPLE v1.7.1
- Numeric input supports inclusive `between MIN and MAX` limits.
- Invalid numeric text is rejected and prompts again.
- Values below or above the configured range are rejected and prompts again.
- Range limits are checked for finite numeric values and valid ordering.
- Native stack VM `INPUT` instruction supports bounded numeric input.
- Expanded tests for inclusive boundaries and invalid range definitions.


## v1.7
- Added inclusive numeric input ranges with `between MIN and MAX`.
- Added retry behavior for invalid numeric input and out-of-range values.
- Added finite-number checks for input and range limits.
- Added native VM support for bounded input.
- Upgraded bytecode format version from 7 to 8.
- Added regression tests for interpreter and compiled VM behavior.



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
