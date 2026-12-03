# Changelog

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
