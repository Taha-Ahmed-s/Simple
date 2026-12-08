# SIMPLE v1.9.1

SIMPLE is a beginner-friendly programming language with natural-English and compact syntax, an interpreter, a compiler, and a stack virtual machine.

## Project structure

```text
simple/
├── __pycache__/       # Generated automatically by Python
├── examples/           # SIMPLE example programs and sample data
├── tests/              # Automated Python tests
├── Changelog.md
├── Readme.md
└── simple.py           # Main SIMPLE implementation
```

## Run SIMPLE

From the project directory:

```bash
python3 simple.py examples/hello.simple
```

## Run the test suite

```bash
python3 -m unittest discover -s tests -v
```

The project includes interpreter/VM runtime-error parity tests.
SIMPLE v1.9.1 focuses on reliability, including:

- Consistent runtime errors between the interpreter and VM.
- Improved interpreter/VM output parity.
- Tests for functions, recursion, and variable scope.
- Tests for modules, lists, and dictionaries.
- Arithmetic and string operation parity.
- Input and validation parity.

The project preserves its single-file architecture and bytecode version 11.
## Compile and run with the stack VM

```bash
python3 simple.py compile example/hello.simple
python3 simple.py run example/hello.sbc
```

## Bytecode compatibility

The current bytecode version is 11. Recompile source files when using a different bytecode version.

---

## Historical release notes

# SIMPLE v1.7.1

SIMPLE v1.7.1 focuses on numeric range validation with retry behavior.

## Syntax

```simple
ask number for age between 1 and 120 with "Enter your age: "
show age
```

The prompt repeats until the user enters a finite number within the inclusive range.
Invalid numeric text, values below the minimum, and values above the maximum are
rejected with a helpful message.

Unbounded numeric input remains supported:

```simple
ask number for quantity with "Quantity: "
```

Text input remains supported:

```simple
ask user for name with "Name: "
```

## Run

```bash
python3 simple.py examples/bounded_input.simple
```

## Compile and run in the native stack VM

```bash
python3 simple.py compile examples/bounded_input.simple
python3 simple.py run examples/bounded_input.sbc
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The package includes the existing regression suite and additional tests for inclusive
boundaries, invalid ranges, non-numeric limits, and compiled-VM boundary handling.

## Bytecode compatibility

This source uses SIMPLE bytecode version 8. Recompile older `.simple` programs to
create compatible `.sbc` files.

# SIMPLE v1.7.2

SIMPLE v1.7.2 adds required text input with retry behavior.

## Required text input

```simple
ask user for name required with "Enter your name: "
show "Welcome, " + name
```

The prompt repeats when the user enters an empty answer or only whitespace. The
original text is preserved when a non-empty answer is accepted; validation checks
`strip()` only to determine whether the answer is blank.

## Other input remains supported

Numeric input with an inclusive range:

```simple
ask number for age between 1 and 120 with "Enter your age: "
show age
```

Optional text input (which still accepts an empty answer):

```simple
ask user for nickname with "Nickname (optional): "
```

Unbounded numeric input:

```simple
ask number for quantity with "Quantity: "
```

`required` is currently supported only for `user` text input.

## Run

```bash
python3 simple.py examples/required_text.simple
```

## Compile and run in the native stack VM

```bash
python3 simple.py compile examples/required_text.simple
python3 simple.py run examples/required_text.sbc
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Bytecode compatibility

This source uses SIMPLE bytecode version 9. Recompile older `.simple` programs
to create compatible `.sbc` files.

# SIMPLE v1.7.3

SIMPLE v1.7.3 adds Natural English choice-based input, while preserving required text input and numeric range validation.

## Choice-based input

```simple
show "Payment"
ask choice for payment_method from ["Cash", "Card", "Bank Transfer"] with "Choose payment method: "
show "Selected: " + payment_method
```

SIMPLE displays a numbered menu. Enter the number for the desired option. The variable receives the selected option's text. Invalid input is rejected and the menu is displayed again.

Choices must be a non-empty list of non-empty text values.

## Existing input features

Required text:

```simple
ask user for name required with "Enter your name: "
show "Welcome, " + name
```

Bounded numeric input:

```simple
ask number for age between 1 and 120 with "Enter your age: "
show age
```

Optional text input:

```simple
ask user for nickname with "Nickname (optional): "
```

## Run

```bash
python3 simple.py examples/choice_input.simple
```

## Compile and run in the native stack VM

```bash
python3 simple.py compile examples/choice_input.simple
python3 simple.py run examples/choice_input.sbc
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Bytecode compatibility

This source uses SIMPLE bytecode version 10. Recompile older `.simple` programs to create compatible `.sbc` files.

# SIMPLE v1.7.4

SIMPLE v1.7.4 adds reusable validation functions, automatic input retry, custom validation messages, and `do-while` loops. It preserves the v1.7.3 input features and existing loop forms.

## Reusable validation functions

```simple
define validation valid_age(value):
    return value >= 18 and value <= 120
end validation

ask number for age using valid_age with "Enter your age: " otherwise show "Age must be between 18 and 120."
show age
```

A validation function:
- Is declared with `define validation` and closed with `end validation`.
- Must accept exactly one parameter.
- Must return `true` or `false`.
- Can be attached to text, number, or choice input with `using`.
- Automatically retries when it returns `false`.
- Can provide a custom retry message with `otherwise show`.

The input variable is assigned only after validation succeeds. Ordinary functions cannot be used as validators.

## Text, numeric, and choice validation

```simple
ask user for username required using valid_username with "Username: " otherwise show "Username is too short."
ask number for age using valid_age with "Age: " otherwise show "Age is outside the allowed range."
ask choice for payment using is_card from ["Cash", "Card"] with "Payment: " otherwise show "Choose Card."
```

The validation function receives the entered text, parsed number, or selected choice text.

## Do-while loop

```simple
let count = 0
do:
    increase count by 1
    show count
while count < 5
end do
```

A `do-while` body executes at least once. It supports nested loops, `break`, and `continue`. Existing `while`, `for each`, and `repeat until` loops remain available. The compiler currently preserves these new constructs through its validated shared-AST execution fallback, so behavior is consistent even though they are not yet lowered to dedicated native VM opcodes.

## Run examples

```bash
python3 simple.py examples/validated_input.simple
python3 simple.py examples/do_while.simple
python3 simple.py examples/validation_and_loops.simple
```

## Compile and run

```bash
python3 simple.py compile examples/validation_and_loops.simple
python3 simple.py run examples/validation_and_loops.sbc
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Bytecode compatibility

SIMPLE v1.7.4 uses bytecode version 11. Recompile older `.simple` files to produce compatible `.sbc` files.
