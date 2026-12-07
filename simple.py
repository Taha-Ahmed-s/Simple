"""
SIMPLE v1.9.0 — consistent interpreter and VM runtime errors.
Supports natural-English and compact syntax, a stack VM, functions, loops, collections, modules, files, and error handling.
"""

from dataclasses import dataclass, fields, is_dataclass
import json
import copy
import math
import sys
from difflib import get_close_matches
from pathlib import Path


@dataclass
class Token:
    kind: str
    value: object
    line: int
    column: int


class SimpleError(Exception):
    pass


def unknown_name_error(kind, name, candidates):
    """Build a helpful unknown-name error with a conservative typo suggestion."""
    message = f"Unknown {kind}: {name}"
    matches = get_close_matches(str(name), sorted(set(candidates)), n=1, cutoff=0.72)
    if matches:
        message += f"\nDid you mean '{matches[0]}'?"
    return SimpleError(message)


def argument_count_error(name, expected_min, expected_max, received):
    """Explain the required argument count and give a direct correction hint."""
    if expected_min == expected_max:
        expected = f"{expected_min} argument(s)"
    else:
        expected = f"between {expected_min} and {expected_max} argument(s)"
    return SimpleError(
        f"{name} expects {expected}, but received {received}.\n"
        "Check the number of values inside the parentheses."
    )


def receiver_type_name(value):
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "dictionary"
    if isinstance(value, str):
        return "text"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return type(value).__name__


def simple_type_name(value):
    """Return SIMPLE's user-facing type name for a runtime value."""
    return receiver_type_name(value)


def operation_type_error(left, operator, right):
    """Explain incompatible operands without exposing Python's raw TypeError."""
    left_type = simple_type_name(left)
    right_type = simple_type_name(right)
    hints = {
        "+": "The + operator works with two numbers, two text values, or two lists.",
        "-": "The - operator requires two numbers.",
        "/": "The / operator requires two numbers.",
        "%": "The % operator requires two numbers.",
        "*": "The * operator works with two numbers, or text/list multiplied by a number.",
        "<": "Use compatible values, such as two numbers or two text values.",
        ">": "Use compatible values, such as two numbers or two text values.",
        "<=": "Use compatible values, such as two numbers or two text values.",
        ">=": "Use compatible values, such as two numbers or two text values.",
    }
    return SimpleError(
        f"Type error: cannot use '{operator}' with {left_type} and {right_type}.\n"
        f"Suggestion: {hints.get(operator, 'Check that both values have compatible types.')}"
    )


def unary_type_error(operator, value):
    value_type = simple_type_name(value)
    if operator == "-":
        hint = "The minus sign can only be used with a number."
    else:
        hint = "Check that this value is supported by the operator."
    return SimpleError(
        f"Type error: cannot use unary '{operator}' with {value_type}.\n"
        f"Suggestion: {hint}"
    )


def declared_type_error(name, expected, value):
    actual = simple_type_name(value)
    return SimpleError(
        f"Type error: variable {name!r} must be {expected}, but received {actual}.\n"
        f"Suggestion: give {name!r} a {expected} value, or change its declared type."
    )


def add_source_location(error, filename, line):
    """Add the same source location prefix to interpreter and VM runtime errors."""
    message = str(error)
    first_line = message.splitlines()[0] if message else ""
    location_prefix = first_line.split(": ", 1)[0]
    already_located = (
        first_line.startswith("Line ")
        or (": " in first_line and location_prefix.rsplit(":", 1)[-1].isdigit())
    )
    if already_located:
        return error
    location = str(Path(filename).resolve()) if filename else "<input>"
    line_number = line if isinstance(line, int) and line > 0 else "?"
    return SimpleError(f"{location}:{line_number}: {message}")


class Lexer:
    TWO_CHAR = {"==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "++", "--"}
    SINGLE = set("+-*/%=()[]{}:,.<>")

    def tokenize(self, source):
        tokens = []
        indent_stack = [0]
        lines = source.expandtabs(4).splitlines()

        for line_no, raw in enumerate(lines, 1):
            # Remove comments while respecting quoted strings.
            cleaned = []
            in_string = False
            quote = None
            escaped = False
            for ch in raw:
                if in_string:
                    cleaned.append(ch)
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == quote:
                        in_string = False
                elif ch in ('"', "'"):
                    in_string, quote = True, ch
                    cleaned.append(ch)
                elif ch == "#":
                    break
                else:
                    cleaned.append(ch)
            line = "".join(cleaned).rstrip()
            if not line.strip():
                continue

            indent = len(line) - len(line.lstrip(" "))
            content = line.lstrip(" ")
            if indent > indent_stack[-1]:
                indent_stack.append(indent)
                tokens.append(Token("INDENT", indent, line_no, 1))
            else:
                while indent < indent_stack[-1]:
                    indent_stack.pop()
                    tokens.append(Token("DEDENT", indent, line_no, 1))
                if indent != indent_stack[-1]:
                    raise SimpleError(f"Line {line_no}: indentation does not match an earlier block.")

            i = 0
            while i < len(content):
                ch = content[i]
                col = indent + i + 1
                if ch.isspace():
                    i += 1
                    continue
                if ch in ('"', "'"):
                    quote = ch
                    i += 1
                    chars = []
                    while i < len(content) and content[i] != quote:
                        if content[i] == "\\" and i + 1 < len(content):
                            i += 1
                            escapes = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'"}
                            chars.append(escapes.get(content[i], content[i]))
                        else:
                            chars.append(content[i])
                        i += 1
                    if i >= len(content):
                        raise SimpleError(f"Line {line_no}: unterminated string.")
                    i += 1
                    tokens.append(Token("STRING", "".join(chars), line_no, col))
                    continue
                if ch.isdigit():
                    start = i
                    while i < len(content) and (content[i].isdigit() or content[i] == "."):
                        i += 1
                    text = content[start:i]
                    try:
                        value = float(text) if "." in text else int(text)
                    except ValueError:
                        raise SimpleError(f"Line {line_no}: invalid number {text!r}.")
                    tokens.append(Token("NUMBER", value, line_no, col))
                    continue
                if ch.isalpha() or ch == "_":
                    start = i
                    while i < len(content) and (content[i].isalnum() or content[i] == "_"):
                        i += 1
                    word = content[start:i]
                    tokens.append(Token("WORD", word, line_no, col))
                    continue
                pair = content[i:i+2]
                if pair in self.TWO_CHAR:
                    tokens.append(Token(pair, pair, line_no, col))
                    i += 2
                    continue
                if ch in self.SINGLE:
                    tokens.append(Token(ch, ch, line_no, col))
                    i += 1
                    continue
                raise SimpleError(f"Line {line_no}, column {col}: unexpected character {ch!r}.")
            tokens.append(Token("NEWLINE", None, line_no, len(raw) + 1))

        while len(indent_stack) > 1:
            indent_stack.pop()
            tokens.append(Token("DEDENT", indent_stack[-1], len(lines) + 1, 1))
        tokens.append(Token("EOF", None, len(lines) + 1, 1))
        return tokens


# AST node classes
@dataclass
class Number: value: object
@dataclass
class String: value: str
@dataclass
class Boolean: value: bool
@dataclass
class Variable: name: str
@dataclass
class ListLiteral: items: list
@dataclass
class Unary: op: str; right: object
@dataclass
class Binary: left: object; op: str; right: object
@dataclass
class SetVariable: name: str; value: object
@dataclass
class CreateVariable: name: str; declared_type: str; value: object
@dataclass
class ChangeVariable: name: str; op: str; value: object
@dataclass
class Show: value: object
@dataclass
class Input: name: str; kind: str; prompt: object; minimum: object = None; maximum: object = None; required: bool = False; choices: object = None; validator: str = None; error_message: object = None
@dataclass
class If: condition: object; body: list; else_body: list
@dataclass
class RepeatUntil: condition: object; body: list
@dataclass
class DoWhile: condition: object; body: list
@dataclass
class While: condition: object; body: list
@dataclass
class ForEach: name: str; iterable: object; body: list
@dataclass
class ListOperation: operation: str; value: object; name: str; index: object = None
@dataclass
class Length: value: object
@dataclass
class DictionaryLiteral: pairs: list
@dataclass
class Index: target: object; key: object
@dataclass
class SetIndex: name: str; key: object; value: object
@dataclass
class BuiltinCall: name: str; arguments: list
@dataclass
class ReadFile: path: object; name: str
@dataclass
class WriteFile: content: object; path: object; append: bool = False
@dataclass
class ImportModule: name: str; alias: str = None
@dataclass
class ModuleMember: module: object; name: str
@dataclass
class MethodCall: target: object; name: str; arguments: list
@dataclass
class ExpressionStatement: value: object
@dataclass
class TryExcept: body: list; handler: list; error_name: str = None
@dataclass
class FunctionDefinition: name: str; parameters: list; body: list; validation: bool = False
@dataclass
class CallFunction: name: str; arguments: list
@dataclass
class Return: value: object
@dataclass
class Break: pass
@dataclass
class Continue: pass


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


# Feature registries are the source of truth for built-in and collection APIs.
# The parser, runtime argument checks, and help library all read these registries.
BUILTIN_FEATURES = {
    "type_of": {
        "kind": "built-in function", "description": "Returns the SIMPLE type of a value.",
        "example": "show type_of(42)  # number", "arguments": 1,
    },
    "to_text": {
        "kind": "built-in function", "description": "Converts a value to text.",
        "example": 'show to_text(42)  # "42"', "arguments": 1,
    },
    "to_number": {
        "kind": "built-in function", "description": "Converts text or another value to a number.",
        "example": 'show to_number("42")  # 42', "arguments": 1,
    },
    "contains": {
        "kind": "built-in function", "description": "Checks whether a list, dictionary, or text contains a value.",
        "example": "show contains([1, 2], 2)  # true", "arguments": 2,
    },
    "index_of": {
        "kind": "built-in function", "description": "Finds a value in a list or text; returns -1 when absent.",
        "example": 'show index_of(["a", "b"], "b")  # 1', "arguments": 2,
    },
    "keys": {
        "kind": "built-in function", "description": "Returns the keys of a dictionary as a list.",
        "example": 'show keys({"name": "Ali"})', "arguments": 1,
    },
    "values": {
        "kind": "built-in function", "description": "Returns the values of a dictionary as a list.",
        "example": 'show values({"name": "Ali"})', "arguments": 1,
    },
}

METHOD_FEATURES = {
    "append": {
        "kind": "list method", "description": "Adds one item to the end of a list.",
        "example": "items.append(4)", "receivers": ("list",), "min_args": 1, "max_args": 1,
    },
    "insert": {
        "kind": "list method", "description": "Inserts an item at a list index.",
        "example": "items.insert(0, 4)", "receivers": ("list",), "min_args": 2, "max_args": 2,
    },
    "remove": {
        "kind": "list/dictionary method", "description": "Removes a matching list item or dictionary key.",
        "example": 'items.remove("apple")', "receivers": ("list", "dictionary"), "min_args": 1, "max_args": 1,
    },
    "index": {
        "kind": "list method", "description": "Returns the index of an item, or -1 if absent.",
        "example": 'show items.index("apple")', "receivers": ("list",), "min_args": 1, "max_args": 1,
    },
    "index_of": {
        "kind": "list method", "description": "Alias for the list index lookup method.",
        "example": 'show items.index_of("apple")', "receivers": ("list",), "min_args": 1, "max_args": 1,
    },
    "contains": {
        "kind": "list/dictionary method", "description": "Checks whether a collection contains a value or key.",
        "example": 'show items.contains("apple")', "receivers": ("list", "dictionary"), "min_args": 1, "max_args": 1,
    },
    "set": {
        "kind": "dictionary method", "description": "Adds or updates a dictionary key and value.",
        "example": 'profile.set("name", "Ali")', "receivers": ("dictionary",), "min_args": 2, "max_args": 2,
    },
    "get": {
        "kind": "dictionary method", "description": "Gets a dictionary value, optionally using a default.",
        "example": 'show profile.get("name", "Unknown")', "receivers": ("dictionary",), "min_args": 1, "max_args": 2,
    },
    "keys": {
        "kind": "dictionary method", "description": "Returns all dictionary keys as a list.",
        "example": "show profile.keys()", "receivers": ("dictionary",), "min_args": 0, "max_args": 0,
    },
    "values": {
        "kind": "dictionary method", "description": "Returns all dictionary values as a list.",
        "example": "show profile.values()", "receivers": ("dictionary",), "min_args": 0, "max_args": 0,
    },
}

LANGUAGE_FEATURES = {
    "length": ("language operation", "Returns the number of items in text, a list, or a dictionary.", 'show length("hello")  # 5'),
    "ask": ("input statement", "Asks the user for text or a number. Supports required text, ranges, choices, and validation.", 'ask user for name with "Your name: "'),
}


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def current(self):
        return self.tokens[self.pos]

    def check(self, kind):
        return self.current().kind == kind

    def advance(self):
        token = self.current()
        if token.kind != "EOF":
            self.pos += 1
        return token

    def match(self, *kinds):
        if self.current().kind in kinds:
            return self.advance()
        return None

    def expect(self, kind, message):
        token = self.match(kind)
        if token is None:
            here = self.current()
            raise SimpleError(f"Line {here.line}: {message}")
        return token

    def skip_newlines(self):
        while self.match("NEWLINE"):
            pass

    def parse(self):
        statements = []
        self.skip_newlines()
        while not self.check("EOF"):
            if self.check("DEDENT"):
                self.advance()
                continue
            start_line = self.current().line
            statement = self.statement()
            statement.line = start_line
            statements.append(statement)
            self.skip_newlines()
        return statements

    def statement(self):
        token = self.current()
        if token.kind == "WORD":
            word = str(token.value).lower()
            if word in ("set", "let"):
                return self.variable_statement()
            if word == "create":
                return self.create_variable_statement()
            if word == "increase":
                return self.change_statement("increase")
            if word == "decrease":
                return self.change_statement("decrease")
            if word == "show":
                return self.show_statement()
            if word == "ask":
                return self.input_statement()
            if word == "if":
                return self.if_statement()
            if word == "repeat":
                return self.repeat_statement()
            if word == "while":
                return self.while_statement()
            if word == "do":
                return self.do_while_statement()
            if word == "for":
                return self.for_statement()
            if word == "add":
                return self.list_operation_statement("add")
            if word == "remove":
                return self.list_operation_statement("remove")
            if word == "insert":
                return self.insert_statement()
            if word == "define":
                return self.function_definition()
            if word == "call":
                return self.function_call()
            if word == "return":
                return self.return_statement()
            if word == "break":
                self.advance()
                return Break()
            if word == "continue":
                self.advance()
                return Continue()
            if word == "import":
                return self.import_statement()
            if word == "read":
                return self.read_file_statement()
            if word == "write":
                return self.write_file_statement(False)
            if word == "append":
                return self.write_file_statement(True)
            if word == "try":
                return self.try_statement()
            if word in ("true", "false"):
                raise SimpleError(f"Line {token.line}: expected a statement, not {word}.")
            # compact assignment/increment, e.g. score++, score += 2
            if self.pos + 1 < len(self.tokens):
                nxt = self.tokens[self.pos + 1]
                if nxt.kind in ("++", "--", "=", "+=", "-=", "*=", "/="):
                    return self.compact_assignment()
                if nxt.kind == ".":
                    return ExpressionStatement(self.expression())
        found = repr(token.value) if token.value is not None else "end of file"
        raise SimpleError(
            f"Line {token.line}: I don't recognize {found} as a statement. "
            "Check the command name and its syntax."
        )

    def variable_statement(self):
        style = self.advance().value.lower()
        name = self.expect("WORD", "expected a variable name").value
        key = None
        if self.match("["):
            key = self.expression()
            self.expect("]", "expected ']' after dictionary key")
        if style == "set":
            self.expect("WORD", "expected 'to' after the variable name")
            if self.tokens[self.pos - 1].value.lower() != "to":
                raise SimpleError(f"Line {self.current().line}: expected 'to'.")
        else:
            self.expect("=", "expected '=' after the variable name")
        value = self.expression()
        return SetIndex(name, key, value) if key is not None else SetVariable(name, value)

    def create_variable_statement(self):
        self.advance()  # create
        type_token = self.expect("WORD", "expected a type after 'create'")
        declared_type = type_token.value.lower()
        allowed = {"number", "text", "boolean", "list", "dictionary"}
        if declared_type not in allowed:
            raise SimpleError(
                f"Line {type_token.line}: unknown type {declared_type!r}. "
                f"Choose number, text, boolean, list, or dictionary."
            )
        name = self.expect("WORD", "expected a variable name").value
        self.expect("=", "expected '=' after the variable name")
        value = self.expression()
        return CreateVariable(name, declared_type, value)

    def change_statement(self, direction):
        self.advance()
        name = self.expect("WORD", "expected a variable name").value
        self.expect("WORD", f"expected 'by' after {name}")
        if self.tokens[self.pos - 1].value.lower() != "by":
            raise SimpleError(f"Line {self.current().line}: expected 'by'.")
        amount = self.expression()
        return ChangeVariable(name, "+" if direction == "increase" else "-", amount)

    def input_statement(self):
        # Examples:
        # ask user for name with "Your name: "
        # ask number for age with "Your age: "
        # ask number for age between 1 and 120 with "Your age: "
        # ask choice for payment from ["Cash", "Card"] with "Payment: "
        self.advance()  # ask
        kind_token = self.expect("WORD", "expected 'user', 'number', or 'choice' after 'ask'")
        kind = kind_token.value.lower()
        if kind not in ("user", "number", "choice"):
            raise SimpleError(f"Line {kind_token.line}: after 'ask', use 'user', 'number', or 'choice'.")
        for_word = self.expect("WORD", "expected 'for' after input type")
        if for_word.value.lower() != "for":
            raise SimpleError(f"Line {for_word.line}: expected 'for' after input type.")
        name = self.expect("WORD", "expected a variable name after 'for'").value
        required = False
        choices = None
        if kind == "choice":
            validator = None
            if self.current().kind == "WORD" and self.current().value.lower() == "using":
                self.advance()
                validator = self.expect("WORD", "expected a validation function name after using").value
            from_word = self.expect("WORD", "expected 'from' and a list of choices")
            if from_word.value.lower() != "from":
                raise SimpleError(f"Line {from_word.line}: expected 'from' before the choices.")
            choices = self.expression()
            with_word = self.expect("WORD", "expected 'with' before the prompt")
            if with_word.value.lower() != "with":
                raise SimpleError(f"Line {with_word.line}: expected 'with' before the prompt.")
            prompt = self.expression()
            error_message = None
            if self.current().kind == "WORD" and self.current().value.lower() == "otherwise":
                self.advance()
                show_word = self.expect("WORD", "expected show after otherwise")
                if show_word.value.lower() != "show":
                    raise SimpleError(f"Line {show_word.line}: expected show after otherwise.")
                error_message = self.expression()
            return Input(name, kind, prompt, choices=choices, validator=validator, error_message=error_message)
        if self.current().kind == "WORD" and self.current().value.lower() == "required":
            required_token = self.advance()
            if kind != "user":
                raise SimpleError(f"Line {required_token.line}: 'required' can only be used with user text input.")
            required = True
        validator = None
        if self.current().kind == "WORD" and self.current().value.lower() == "using":
            self.advance()
            validator = self.expect("WORD", "expected a validation function name after using").value
        minimum = maximum = None
        if self.current().kind == "WORD" and self.current().value.lower() == "between":
            between_word = self.advance()
            if kind != "number":
                raise SimpleError(f"Line {between_word.line}: 'between' can only be used with numeric input.")
            minimum = self.expression(3)
            and_word = self.expect("WORD", "expected 'and' between the minimum and maximum")
            if and_word.value.lower() != "and":
                raise SimpleError(f"Line {and_word.line}: expected 'and' between the minimum and maximum.")
            maximum = self.expression(3)
        with_word = self.expect("WORD", "expected 'with' before the prompt")
        if with_word.value.lower() != "with":
            raise SimpleError(f"Line {with_word.line}: expected 'with' before the prompt.")
        prompt = self.expression()
        error_message = None
        if self.current().kind == "WORD" and self.current().value.lower() == "otherwise":
            self.advance()
            show_word = self.expect("WORD", "expected show after otherwise")
            if show_word.value.lower() != "show":
                raise SimpleError(f"Line {show_word.line}: expected show after otherwise.")
            error_message = self.expression()
        return Input(name, kind, prompt, minimum, maximum, required, None, validator, error_message)

    def show_statement(self):
        self.advance()
        if self.match("("):
            value = self.expression()
            self.expect(")", "expected ')' after show expression")
        else:
            value = self.expression()
        return Show(value)

    def expect_end_marker(self, block_name):
        self.skip_newlines()
        token = self.expect("WORD", f"expected 'end {block_name}'")
        if token.value.lower() != "end":
            raise SimpleError(f"Line {token.line}: expected 'end {block_name}'.")
        name = self.expect("WORD", f"expected '{block_name}' after 'end'")
        if name.value.lower() != block_name:
            raise SimpleError(
                f"Line {name.line}: this block ends with 'end {name.value}', "
                f"but it was opened as '{block_name}'. Expected 'end {block_name}'."
            )

    def parse_if_condition_and_body(self):
        # The IF keyword has already been consumed.
        self.match("(")  # optional compact-style parentheses
        condition = self.expression()
        if self.tokens[self.pos - 1].kind != ")":
            self.match(")")  # optional closing parenthesis
        self.expect(":", "expected ':' after if condition")
        return condition, self.block()

    def parse_else_if_chain(self):
        """Parse an else-if branch; the whole chain has one 'end if'."""
        self.skip_newlines()
        if self.current().kind != "WORD" or self.current().value.lower() != "else":
            return []
        self.advance()  # else

        if self.current().kind == "WORD" and self.current().value.lower() == "if":
            self.advance()  # if
            condition, body = self.parse_if_condition_and_body()
            return [If(condition, body, self.parse_else_if_chain())]

        self.expect(":", "expected ':' after else")
        return self.block()

    def if_statement(self):
        self.advance()  # if
        condition, body = self.parse_if_condition_and_body()
        else_body = self.parse_else_if_chain()
        self.expect_end_marker("if")
        return If(condition, body, else_body)

    def repeat_statement(self):
        self.advance()
        if self.current().kind == "WORD" and self.current().value.lower() == "until":
            self.advance()
            self.match("(")
            condition = self.expression()
            self.match(")")
            self.expect(":", "expected ':' after repeat-until condition")
            body = self.block()
            self.expect_end_marker("repeat")
            return RepeatUntil(condition, body)
        raise SimpleError(f"Line {self.current().line}: expected 'repeat until condition:'.")

    def while_statement(self):
        self.advance()  # while
        self.match("(")
        condition = self.expression()
        self.match(")")
        self.expect(":", "expected ':' after while condition")
        body = self.block()
        self.expect_end_marker("while")
        return While(condition, body)

    def do_while_statement(self):
        self.advance()  # do
        self.expect(":", "expected ':' after do")
        body = self.block()
        while_word = self.expect("WORD", "expected while condition after do block")
        if while_word.value.lower() != "while":
            raise SimpleError(f"Line {while_word.line}: expected 'while' after do block.")
        self.match("(")
        condition = self.expression()
        self.match(")")
        self.expect_end_marker("do")
        return DoWhile(condition, body)

    def for_statement(self):
        self.advance()  # for
        # Natural-English: for each item in items:
        # Compact:        for item in items:
        if self.current().kind == "WORD" and self.current().value.lower() == "each":
            self.advance()
        name = self.expect("WORD", "expected a loop variable after 'for'").value
        keyword = self.expect("WORD", "expected 'in' after the loop variable")
        if keyword.value.lower() != "in":
            raise SimpleError(f"Line {keyword.line}: expected 'in' after the loop variable.")
        iterable = self.expression()
        self.expect(":", "expected ':' after for-each expression")
        body = self.block()
        self.expect_end_marker("for")
        return ForEach(name, iterable, body)

    def list_operation_statement(self, operation):
        start = self.advance()
        value = self.expression()
        relation = self.expect("WORD", f"expected 'to' after value" if operation == "add" else "expected 'from' after value")
        expected = "to" if operation == "add" else "from"
        if relation.value.lower() != expected:
            raise SimpleError(f"Line {relation.line}: expected '{expected}'.")
        name = self.expect("WORD", "expected a list variable name").value
        return ListOperation(operation, value, name)

    def import_statement(self):
        self.advance()
        token = self.advance()
        if token.kind not in ("WORD", "STRING"):
            raise SimpleError(f"Line {token.line}: expected a module name or file path after 'import'.")
        alias = None
        if self.current().kind == "WORD" and self.current().value.lower() == "as":
            self.advance()
            alias_token = self.expect("WORD", "expected a module alias after 'as'")
            alias = str(alias_token.value)
        return ImportModule(str(token.value), alias)

    def insert_statement(self):
        token = self.advance()  # insert
        value = self.expression()
        at = self.expect("WORD", "expected 'at' after the value")
        if at.value.lower() != "at":
            raise SimpleError(f"Line {at.line}: expected 'at'.")
        index = self.expression()
        into = self.expect("WORD", "expected 'in' after the index")
        if into.value.lower() != "in":
            raise SimpleError(f"Line {into.line}: expected 'in'.")
        name = self.expect("WORD", "expected a list name after 'in'").value
        return ListOperation("insert", value, name, index)

    def read_file_statement(self):
        self.advance()  # read
        keyword = self.expect("WORD", "expected 'file' after 'read'")
        if keyword.value.lower() != "file":
            raise SimpleError(f"Line {keyword.line}: expected 'file' after 'read'.")
        path = self.expression()
        into = self.expect("WORD", "expected 'into' after file path")
        if into.value.lower() != "into":
            raise SimpleError(f"Line {into.line}: expected 'into' after file path.")
        name = self.expect("WORD", "expected a variable name after 'into'").value
        return ReadFile(path, name)

    def write_file_statement(self, append):
        self.advance()  # write / append
        content = self.expression()
        relation = self.expect("WORD", "expected 'to' before 'file'")
        if relation.value.lower() != "to":
            raise SimpleError(f"Line {relation.line}: expected 'to'.")
        file_word = self.expect("WORD", "expected 'file' after 'to'")
        if file_word.value.lower() != "file":
            raise SimpleError(f"Line {file_word.line}: expected 'file'.")
        path = self.expression()
        return WriteFile(content, path, append)

    def try_statement(self):
        self.advance()  # try
        self.expect(":", "expected ':' after try")
        body = self.block()
        self.skip_newlines()
        except_word = self.expect("WORD", "expected 'except' after try block")
        if except_word.value.lower() != "except":
            raise SimpleError(f"Line {except_word.line}: expected 'except'.")
        error_name = None
        if self.current().kind == "WORD" and self.current().value.lower() != "end":
            error_name = self.advance().value
        self.expect(":", "expected ':' after except")
        handler = self.block()
        self.expect_end_marker("try")
        return TryExcept(body, handler, error_name)

    def block(self):
        self.expect("NEWLINE", "expected a new line after ':'")
        self.skip_newlines()
        self.expect("INDENT", "expected an indented block")
        body = []
        self.skip_newlines()
        while not self.check("DEDENT") and not self.check("EOF"):
            start_line = self.current().line
            statement = self.statement()
            statement.line = start_line
            body.append(statement)
            self.skip_newlines()
        self.expect("DEDENT", "expected the end of the indented block")
        return body

    def function_definition(self):
        self.advance()  # define
        keyword = self.expect("WORD", "expected 'function' or 'validation' after 'define'")
        validation = keyword.value.lower() == "validation"
        if keyword.value.lower() not in ("function", "validation"):
            raise SimpleError(f"Line {keyword.line}: expected 'function' or 'validation' after 'define'.")
        name = self.expect("WORD", "expected a function name").value
        parameters = []
        if self.match("("):
            if not self.check(")"):
                parameters.append(self.expect("WORD", "expected a parameter name").value)
                while self.match(","):
                    parameters.append(self.expect("WORD", "expected a parameter name after ','").value)
            self.expect(")", "expected ')' after function parameters")
        if len(parameters) != len(set(parameters)):
            raise SimpleError(f"Line {keyword.line}: duplicate function parameter.")
        self.expect(":", "expected ':' after function name or parameters")
        body = self.block()
        self.expect_end_marker("validation" if validation else "function")
        if validation and len(parameters) != 1:
            raise SimpleError(f"Line {keyword.line}: a validation function must have exactly one parameter.")
        return FunctionDefinition(name, parameters, body, validation)

    def function_call(self):
        return self.parse_call()

    def parse_call(self, call_already_consumed=False):
        if not call_already_consumed:
            self.expect("WORD", "expected 'call'")  # call
        name = self.expect("WORD", "expected a function name after 'call'").value
        while self.match("."):
            member = self.expect("WORD", "expected a member name after '.'")
            name += "." + str(member.value)
        arguments = []
        if self.match("("):
            if not self.check(")"):
                arguments.append(self.expression())
                while self.match(","):
                    arguments.append(self.expression())
            self.expect(")", "expected ')' after function arguments")
        return CallFunction(name, arguments)

    def return_statement(self):
        self.advance()  # return
        if self.check("NEWLINE") or self.check("DEDENT") or self.check("EOF"):
            return Return(None)
        return Return(self.expression())

    def compact_assignment(self):
        name = self.advance().value
        op = self.advance().kind
        if op in ("++", "--"):
            return ChangeVariable(name, "+" if op == "++" else "-", Number(1))
        value = self.expression()
        if op == "=":
            return SetVariable(name, value)
        return ChangeVariable(name, op[0], value)

    # Pratt expression parser
    PRECEDENCE = {
        "or": 1, "and": 2,
        "==": 3, "!=": 3, "<": 3, ">": 3, "<=": 3, ">=": 3,
        "is": 3, "is_equal": 3, "is_not_equal": 3,
        "is_greater": 3, "is_less": 3,
        "is_greater_equal": 3, "is_less_equal": 3,
        "+": 4, "-": 4, "plus": 4, "minus": 4,
        "*": 5, "/": 5, "%": 5, "times": 5, "divided": 5,
    }

    def expression(self, min_prec=0):
        left = self.prefix()
        while True:
            if self.check("["):
                self.advance()
                key = self.expression()
                self.expect("]", "expected ']' after index")
                left = Index(left, key)
                continue
            op, consumed = self.peek_operator()
            if op is None or self.PRECEDENCE.get(op, -1) < min_prec:
                break
            for _ in range(consumed):
                self.advance()
            # English comparison phrases
            if op == "is_equal":
                if self.current().kind == "WORD" and self.current().value.lower() == "to":
                    self.advance()
                op = "=="
            elif op == "is_not_equal":
                if self.current().kind == "WORD" and self.current().value.lower() == "to":
                    self.advance()
                op = "!="
            elif op in ("is_greater", "is_less", "is_greater_equal", "is_less_equal"):
                op = {
                    "is_greater": ">", "is_less": "<",
                    "is_greater_equal": ">=", "is_less_equal": "<="
                }[op]
                if self.current().kind == "WORD" and self.current().value.lower() == "to":
                    self.advance()
            elif op in ("plus", "minus", "times"):
                op = {"plus": "+", "minus": "-", "times": "*"}[op]
            elif op == "divided":
                self.expect("WORD", "expected 'by' after 'divided'")
                if self.tokens[self.pos-1].value.lower() != "by":
                    raise SimpleError("Expected 'divided by'.")
                op = "/"
            elif op in ("and", "or"):
                pass
            right = self.expression(self.PRECEDENCE.get(op, 3) + 1)
            left = Binary(left, op, right)
        return left

    def peek_operator(self):
        t = self.current()
        if t.kind in ("+", "-", "*", "/", "%", "==", "!=", "<", ">", "<=", ">="):
            return t.kind, 1
        if t.kind == "WORD":
            w = t.value.lower()
            if w in ("and", "or", "plus", "minus", "times", "divided"):
                return w, 1
            if w == "is":
                following = [x.value.lower() if x.kind == "WORD" else x.kind
                             for x in self.tokens[self.pos+1:self.pos+7]]
                if following[:4] == ["greater", "than", "or", "equal"]:
                    consumed = 6 if len(following) >= 5 and following[4] == "to" else 5
                    return "is_greater_equal", consumed
                if following[:4] == ["less", "than", "or", "equal"]:
                    consumed = 6 if len(following) >= 5 and following[4] == "to" else 5
                    return "is_less_equal", consumed
                if following[:2] == ["greater", "than"]:
                    return "is_greater", 3
                if following[:2] == ["less", "than"]:
                    return "is_less", 3
                if following[:2] == ["not", "equal"]:
                    consumed = 4 if len(following) >= 3 and following[2] == "to" else 3
                    return "is_not_equal", consumed
                if following[:1] == ["equal"]:
                    consumed = 3 if len(following) >= 2 and following[1] == "to" else 2
                    return "is_equal", consumed
                raise SimpleError(f"Line {t.line}: expected a comparison after 'is'.")
            if w == "greater" and self.pos + 1 < len(self.tokens):
                phrase = [x.value.lower() if x.kind == "WORD" else x.kind
                           for x in self.tokens[self.pos:self.pos+5]]
                if phrase[:3] == ["greater", "than", "or"] and len(phrase) >= 4 and phrase[3] == "equal":
                    consumed = 5 if len(phrase) >= 5 and phrase[4] == "to" else 4
                    return ">=", consumed
                if phrase[:2] == ["greater", "than"]:
                    return ">", 2
            if w == "less" and self.pos + 1 < len(self.tokens):
                phrase = [x.value.lower() if x.kind == "WORD" else x.kind
                           for x in self.tokens[self.pos:self.pos+5]]
                if phrase[:3] == ["less", "than", "or"] and len(phrase) >= 4 and phrase[3] == "equal":
                    consumed = 5 if len(phrase) >= 5 and phrase[4] == "to" else 4
                    return "<=", consumed
                if phrase[:2] == ["less", "than"]:
                    return "<", 2
        return None, 0

    def prefix(self):
        token = self.advance()
        if token.kind == "NUMBER":
            return Number(token.value)
        if token.kind == "STRING":
            return String(token.value)
        if token.kind == "(":
            expr = self.expression()
            self.expect(")", "expected ')'")
            return expr
        if token.kind == "[":
            items = []
            if not self.check("]"):
                items.append(self.expression())
                while self.match(","):
                    items.append(self.expression())
            self.expect("]", "expected ']' after list")
            return ListLiteral(items)
        if token.kind == "{":
            pairs = []
            if not self.check("}"):
                while True:
                    key = self.expression()
                    self.expect(":", "expected ':' between dictionary key and value")
                    value = self.expression()
                    pairs.append((key, value))
                    if not self.match(","):
                        break
            self.expect("}", "expected '}' after dictionary")
            return DictionaryLiteral(pairs)
        if token.kind == "WORD":
            word = token.value.lower()
            if word == "call":
                return self.parse_call(call_already_consumed=True)
            if word == "true": return Boolean(True)
            if word == "false": return Boolean(False)
            if word == "not": return Unary("not", self.expression(6))
            if word in BUILTIN_FEATURES:
                if not self.match("("):
                    raise SimpleError(f"Line {token.line}: expected '(' after {word}.")
                arguments = []
                if not self.check(")"):
                    arguments.append(self.expression())
                    while self.match(","):
                        arguments.append(self.expression())
                self.expect(")", f"expected ')' after {word} arguments")
                return BuiltinCall(word, arguments)
            if word == "length":
                if self.match("("):
                    value = self.expression()
                    self.expect(")", "expected ')' after length argument")
                    return Length(value)
                if self.current().kind == "WORD" and self.current().value.lower() == "of":
                    self.advance()
                    return Length(self.expression(6))
                raise SimpleError(f"Line {token.line}: expected 'of' or '(' after length.")
            if word == "minus": return Unary("-", self.expression(6))
            expression = Variable(token.value)
            while self.match("."):
                member = self.expect("WORD", "expected a member name after '.'")
                if self.match("("):
                    arguments = []
                    if not self.check(")"):
                        arguments.append(self.expression())
                        while self.match(","):
                            arguments.append(self.expression())
                    self.expect(")", "expected ')' after method arguments")
                    expression = MethodCall(expression, str(member.value), arguments)
                else:
                    expression = ModuleMember(expression, str(member.value))
            return expression
        if token.kind == "-":
            return Unary("-", self.expression(6))
        raise SimpleError(f"Line {token.line}: expected a value or expression.")


@dataclass
class SimpleModule:
    path: Path
    interpreter: object
    loading: bool = True


@dataclass
class LibraryFunction:
    name: str


class DebugQuitSignal(Exception):
    """Raised when the user exits the interactive debugger."""


class SimpleDebugger:
    """Interactive statement-level debugger for the tree-walking interpreter."""

    def __init__(self, source_lines):
        self.source_lines = source_lines
        self.continuous = False
        # Map source line numbers to an optional condition AST. None means unconditional.
        self.breakpoints = {}
        self.stepping_over = False
        self.step_over_depth = 0
        self.watches = set()

    @staticmethod
    def parse_breakpoint_condition(source):
        tokens = Lexer().tokenize(source)
        parser = Parser(tokens)
        condition = parser.expression()
        parser.skip_newlines()
        if not parser.check("EOF"):
            token = parser.current()
            raise SimpleError(f"Line {token.line}: unexpected content in breakpoint condition.")
        return condition

    def snapshot_watches(self, interpreter):
        snapshot = {}
        for name in self.watches:
            if name not in interpreter.variables:
                snapshot[name] = (False, None)
                continue
            value = interpreter.variables[name]
            try:
                value = copy.deepcopy(value)
            except Exception:
                value = repr(value)
            snapshot[name] = (True, value)
        return snapshot

    def after_statement(self, statement, interpreter, before):
        for name in sorted(self.watches):
            existed_before, old_value = before.get(name, (False, None))
            exists_now = name in interpreter.variables
            if not existed_before and not exists_now:
                continue
            if existed_before and exists_now:
                current = interpreter.variables[name]
                try:
                    current_copy = copy.deepcopy(current)
                except Exception:
                    current_copy = repr(current)
                if old_value == current_copy:
                    continue
                print(f"[WATCH] {name}: {old_value!r} -> {current!r}")
            elif exists_now:
                print(f"[WATCH] {name}: <undefined> -> {interpreter.variables[name]!r}")
            else:
                print(f"[WATCH] {name}: {old_value!r} -> <deleted>")

    def before_statement(self, statement, interpreter):
        line = getattr(statement, "line", None)
        source = self.source_lines[line - 1].strip() if isinstance(line, int) and 1 <= line <= len(self.source_lines) else ""

        # While stepping over a call, silently run deeper function bodies.
        # Stop again when execution returns to the original function depth.
        if self.stepping_over:
            if interpreter.function_depth > self.step_over_depth:
                return
            self.stepping_over = False

        # A breakpoint interrupts continue mode before the selected statement runs.
        # Conditional expressions are evaluated against the current interpreter state.
        if line in self.breakpoints and self.continuous:
            condition = self.breakpoints[line]
            should_pause = condition is None
            if condition is not None:
                try:
                    should_pause = bool(interpreter.evaluate(condition))
                except SimpleError as error:
                    self.continuous = False
                    print(f"\n[BREAKPOINT ERROR] Line {line}: {error}")
                    print("[BREAKPOINT] Paused so you can inspect the program.")
                    should_pause = True
            if should_pause:
                self.continuous = False
                print(f"\n[BREAKPOINT] Paused at line {line}")

        print(f"\n[LINE {line}] {source}")
        while not self.continuous:
            command = input("debug> ").strip()
            lowered = command.lower()
            if lowered in ("", "step", "s"):
                return
            if lowered in ("continue", "c"):
                self.continuous = True
                return
            if lowered in ("next", "n", "step over"):
                self.stepping_over = True
                self.step_over_depth = interpreter.function_depth
                return
            if lowered in ("stack", "bt", "backtrace"):
                print("[CALL STACK]")
                print("  1. main")
                for index, frame in enumerate(interpreter.call_stack, 2):
                    args = ", ".join(
                        f"{name}={value!r}" for name, value in frame["arguments"].items()
                    )
                    suffix = f"({args})" if args else "()"
                    print(f"  {index}. {frame['name']}{suffix}")
                continue
            if lowered in ("variables", "vars", "v"):
                if interpreter.variables:
                    print("[VARIABLES]")
                    for name in sorted(interpreter.variables):
                        print(f"  {name} = {interpreter.variables[name]!r}")
                else:
                    print("[VARIABLES] No variables defined.")
                continue
            if lowered.startswith("set "):
                try:
                    tokens = Lexer().tokenize(command)
                    parser = Parser(tokens)
                    update = parser.statement()
                    parser.skip_newlines()
                    if not parser.check("EOF") or not isinstance(update, SetVariable):
                        raise SimpleError("Use: set <existing variable> to <value>")
                    if update.name not in interpreter.variables:
                        raise unknown_name_error("variable", update.name, interpreter.variables.keys())
                    new_value = interpreter.evaluate(update.value)
                    interpreter.check_declared_type(update.name, new_value)
                    interpreter.variables[update.name] = new_value
                    print(f"[DEBUGGER] {update.name} updated to {new_value!r}")
                except SimpleError as error:
                    print(f"[DEBUGGER ERROR] {error}")
                continue
            if lowered.startswith("create "):
                try:
                    tokens = Lexer().tokenize(command)
                    parser = Parser(tokens)
                    creation = parser.statement()
                    parser.skip_newlines()
                    if not parser.check("EOF") or not isinstance(creation, CreateVariable):
                        raise SimpleError("Use: create <type> <name> = <value>")
                    if creation.name in interpreter.variables:
                        raise SimpleError(f"Variable already exists: {creation.name}")
                    new_value = interpreter.evaluate(creation.value)
                    if not interpreter.type_matches(new_value, creation.declared_type):
                        raise declared_type_error(creation.name, creation.declared_type, new_value)
                    interpreter.variables[creation.name] = new_value
                    interpreter.variable_types[creation.name] = creation.declared_type
                    print(f"[DEBUGGER] Created {creation.declared_type} variable {creation.name} = {new_value!r}")
                except SimpleError as error:
                    print(f"[DEBUGGER ERROR] {error}")
                continue
            if lowered.startswith("delete "):
                try:
                    tokens = [token for token in Lexer().tokenize(command) if token.kind != "NEWLINE"]
                    if (len(tokens) != 3 or tokens[0].kind != "WORD"
                            or str(tokens[0].value).lower() != "delete"
                            or tokens[1].kind != "WORD" or tokens[2].kind != "EOF"):
                        raise SimpleError("Use: delete <existing variable>")
                    name = str(tokens[1].value)
                    if name not in interpreter.variables:
                        raise unknown_name_error("variable", name, interpreter.variables.keys())
                    del interpreter.variables[name]
                    interpreter.variable_types.pop(name, None)
                    print(f"[DEBUGGER] Deleted variable {name}")
                except SimpleError as error:
                    print(f"[DEBUGGER ERROR] {error}")
                continue
            if lowered.startswith("watch "):
                name = command.split(None, 1)[1].strip()
                if not name.isidentifier():
                    print("Usage: watch <variable>")
                elif name not in interpreter.variables:
                    print(f"[WATCH ERROR] Unknown variable: {name}")
                elif name in self.watches:
                    print(f"[WATCH] Already watching {name}")
                else:
                    self.watches.add(name)
                    print(f"[WATCH] Now watching {name} = {interpreter.variables[name]!r}")
                continue
            if lowered.startswith("unwatch "):
                name = command.split(None, 1)[1].strip()
                if name in self.watches:
                    self.watches.remove(name)
                    print(f"[WATCH] Stopped watching {name}")
                else:
                    print(f"[WATCH] {name} is not being watched")
                continue
            if lowered == "watches":
                if self.watches:
                    print("[WATCHES]")
                    for name in sorted(self.watches):
                        if name in interpreter.variables:
                            print(f"  {name} = {interpreter.variables[name]!r}")
                        else:
                            print(f"  {name} = <undefined>")
                else:
                    print("[WATCHES] No variables being watched.")
                continue
            if lowered in ("where", "w"):
                print(f"[WHERE] Line {line}: {source}")
                continue
            if lowered in ("breakpoints", "bl"):
                if self.breakpoints:
                    print("[BREAKPOINTS]")
                    for target in sorted(self.breakpoints):
                        condition = self.breakpoints[target]
                        if condition is None:
                            print(f"  Line {target} (always)")
                        else:
                            print(f"  Line {target} (conditional)")
                else:
                    print("[BREAKPOINTS] No breakpoints set.")
                continue
            if lowered.startswith("break "):
                value = command.split(None, 1)[1]
                try:
                    lowered_value = value.lower()
                    marker = lowered_value.find(" when ")
                    if marker >= 0:
                        line_text = value[:marker]
                        condition_text = value[marker + len(" when "):]
                        separator = " when "
                    else:
                        line_text, separator, condition_text = value, "", ""
                    target = int(line_text.strip())
                    if target < 1:
                        raise ValueError
                    condition = None
                    if separator:
                        if not condition_text.strip():
                            raise ValueError
                        condition = self.parse_breakpoint_condition(condition_text.strip())
                except ValueError:
                    print("Usage: break <positive line number> [when <condition>]")
                    continue
                except SimpleError as error:
                    print(f"[BREAKPOINT ERROR] {error}")
                    continue
                self.breakpoints[target] = condition
                if condition is None:
                    print(f"[BREAKPOINT] Set at line {target}")
                else:
                    print(f"[BREAKPOINT] Set conditional breakpoint at line {target}")
                continue
            if lowered.startswith("clear "):
                value = command.split(None, 1)[1]
                try:
                    target = int(value)
                except ValueError:
                    print("Usage: clear <line number>")
                    continue
                if target in self.breakpoints:
                    del self.breakpoints[target]
                    print(f"[BREAKPOINT] Cleared at line {target}")
                else:
                    print(f"[BREAKPOINT] No breakpoint at line {target}")
                continue
            if lowered in ("quit", "q", "exit"):
                raise DebugQuitSignal()
            print("Commands: step, next, continue, variables, watch <variable>, unwatch <variable>, watches, set <name> to <value>, create <type> <name> = <value>, delete <name>, stack, where, break <line> [when <condition>], clear <line>, breakpoints, quit")


class Interpreter:
    def __init__(self, max_loop_iterations=100_000, current_file=None, module_cache=None):
        self.variables = {}
        self.variable_types = {}
        self.functions = {}
        self.function_depth = 0
        self.loop_depth = 0
        self.max_loop_iterations = max_loop_iterations
        self.current_file = Path(current_file).resolve() if current_file else None
        self.imported_modules = set()
        self.module_cache = module_cache if module_cache is not None else {}
        self.debugger = None
        self.call_stack = []

    @staticmethod
    @staticmethod
    def library_catalogue():
        """Build help entries from the same registries used by the parser and runtime."""
        records = {}
        for name, spec in BUILTIN_FEATURES.items():
            records.setdefault(name, []).append((spec["kind"], spec["description"], spec["example"]))
        for name, spec in METHOD_FEATURES.items():
            records.setdefault(name, []).append((spec["kind"], spec["description"], spec["example"]))
        for name, record in LANGUAGE_FEATURES.items():
            records.setdefault(name, []).append(record)

        catalogue = {}
        for name, entries in records.items():
            kinds = " / ".join(dict.fromkeys(entry[0] for entry in entries))
            descriptions = " ".join(dict.fromkeys(entry[1] for entry in entries))
            examples = "\n".join(dict.fromkeys(entry[2] for entry in entries))
            catalogue[name] = (kinds, descriptions, examples)
        return catalogue

    def run_library_function(self, name, args):
        catalogue = self.library_catalogue()
        if name == "help":
            if len(args) > 1:
                raise SimpleError("eng_library.help expects zero or one argument.")
            if not args:
                lines = ["SIMPLE English Function & Method Library", ""]
                for feature, (kind, description, _) in catalogue.items():
                    lines.append(f"{feature} ({kind}) - {description}")
                lines.append("\nUse eng_library.help(\"name\") for details or eng_library.search(\"word\") to search.")
                result = "\n".join(lines)
            else:
                feature = str(args[0]).strip()
                if feature not in catalogue:
                    matches = get_close_matches(feature, sorted(catalogue), n=3, cutoff=0.55)
                    suggestion = f"\nSimilar features: {', '.join(matches)}" if matches else ""
                    result = f"No help found for {feature!r}.{suggestion}"
                else:
                    kind, description, example = catalogue[feature]
                    result = f"{feature} ({kind})\n{description}\nExample:\n{example}"
            print(result)
            return result
        if name == "search":
            if len(args) != 1 or not isinstance(args[0], str):
                raise SimpleError("eng_library.search expects one text argument.")
            query = args[0].strip().lower()
            if not query:
                raise SimpleError("Please provide a word to search for.")
            matches = []
            for feature, (kind, description, _) in catalogue.items():
                if query in feature.lower() or query in kind.lower() or query in description.lower():
                    matches.append(f"{feature} ({kind}) - {description}")
            result = "\n".join(matches) if matches else f"No SIMPLE features found for {args[0]!r}."
            print(result)
            return result
        raise SimpleError(f"Unknown eng_library function: {name}.")

    def create_builtin_module(self, name):
        if name != "eng_library":
            return None
        module_path = Path("__builtin_eng_library__").resolve()
        module_interpreter = Interpreter(
            max_loop_iterations=self.max_loop_iterations,
            current_file=self.current_file,
            module_cache=self.module_cache,
        )
        module_interpreter.functions["help"] = LibraryFunction("help")
        module_interpreter.functions["search"] = LibraryFunction("search")
        return SimpleModule(module_path, module_interpreter, False)

    def resolve_path(self, value):
        path = Path(str(value))
        if not path.is_absolute() and self.current_file:
            path = self.current_file.parent / path
        return path.resolve()

    @staticmethod
    def type_matches(value, declared_type):
        if declared_type == "number":
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        if declared_type == "text":
            return isinstance(value, str)
        if declared_type == "boolean":
            return isinstance(value, bool)
        if declared_type == "list":
            return isinstance(value, list)
        if declared_type == "dictionary":
            return isinstance(value, dict)
        return False

    def check_declared_type(self, name, value):
        declared_type = self.variable_types.get(name)
        if declared_type and not self.type_matches(value, declared_type):
            raise declared_type_error(name, declared_type, value)

    def invoke_method(self, target, name, args):
        spec = METHOD_FEATURES.get(name)
        receiver = receiver_type_name(target)
        if spec is None or receiver not in (spec["receivers"] if spec else ()):
            available = sorted(
                method_name for method_name, method_spec in METHOD_FEATURES.items()
                if receiver in method_spec["receivers"]
            )
            message = f"Unknown or unsupported {receiver} method: {name}."
            matches = get_close_matches(str(name), available, n=1, cutoff=0.68)
            if matches:
                message += f"\nDid you mean '{matches[0]}'?"
            if available:
                message += f"\nAvailable {receiver} methods: {', '.join(available)}."
            else:
                message += f"\nMethods are not supported for values of type {receiver}."
            raise SimpleError(message)
        if not spec["min_args"] <= len(args) <= spec["max_args"]:
            raise argument_count_error(
                f"Method {name}()", spec["min_args"], spec["max_args"], len(args)
            )
        if isinstance(target, list):
            if name == "append" and len(args) == 1:
                target.append(args[0])
                return None
            if name == "insert" and len(args) == 2:
                index, value = args
                if not isinstance(index, int) or index < 0 or index > len(target):
                    raise SimpleError("List insert index must be a valid whole-number index.")
                target.insert(index, value)
                return None
            if name == "remove" and len(args) == 1:
                try:
                    target.remove(args[0])
                except ValueError:
                    raise SimpleError(f"Cannot remove {args[0]!r}: value not found.")
                return None
            if name in ("index", "index_of") and len(args) == 1:
                try:
                    return target.index(args[0])
                except ValueError:
                    return -1
            if name == "contains" and len(args) == 1:
                return args[0] in target
        if isinstance(target, dict):
            if name == "set" and len(args) == 2:
                try:
                    target[args[0]] = args[1]
                except TypeError:
                    raise SimpleError("Dictionary keys must be hashable values.")
                return None
            if name == "get" and len(args) in (1, 2):
                try:
                    return target.get(args[0], args[1] if len(args) == 2 else None)
                except TypeError:
                    raise SimpleError("Dictionary keys must be hashable values.")
            if name == "remove" and len(args) == 1:
                if args[0] not in target:
                    raise SimpleError(f"Dictionary key not found: {args[0]!r}.")
                del target[args[0]]
                return None
            if name == "contains" and len(args) == 1:
                return args[0] in target
            if name == "keys" and not args:
                return list(target.keys())
            if name == "values" and not args:
                return list(target.values())
        raise SimpleError(f"Unsupported method or arguments: {name}({len(args)} argument(s)).")

    def invoke_builtin(self, name, args):
        spec = BUILTIN_FEATURES.get(name)
        if spec is None:
            raise unknown_name_error("built-in function", name, BUILTIN_FEATURES.keys())
        expected = spec["arguments"]
        if len(args) != expected:
            raise argument_count_error(name + "()", expected, expected, len(args))
        value = args[0]
        if name == "type_of":
            if isinstance(value, bool): return "boolean"
            if isinstance(value, (int, float)): return "number"
            if isinstance(value, str): return "text"
            if isinstance(value, list): return "list"
            if isinstance(value, dict): return "dictionary"
            return "unknown"
        if name == "to_text":
            return str(value)
        if name == "to_number":
            try:
                return float(value) if isinstance(value, str) and "." in value else int(value)
            except (ValueError, TypeError):
                raise SimpleError(f"Cannot convert {value!r} to a number.")
        if name == "contains":
            try:
                return args[1] in value
            except TypeError:
                raise SimpleError("contains expects a list, dictionary, or text as its first argument.")
        if name == "index_of":
            if not isinstance(value, (list, str)):
                raise SimpleError("index_of expects a list or text as its first argument.")
            try:
                return value.index(args[1])
            except ValueError:
                return -1
        if name == "keys":
            if not isinstance(value, dict): raise SimpleError("keys expects a dictionary.")
            return list(value.keys())
        if name == "values":
            if not isinstance(value, dict): raise SimpleError("values expects a dictionary.")
            return list(value.values())

    def evaluate(self, node):
        if isinstance(node, CallFunction): return self.invoke_function(node)
        if isinstance(node, Number): return node.value
        if isinstance(node, String): return node.value
        if isinstance(node, Boolean): return node.value
        if isinstance(node, Variable):
            if node.name not in self.variables:
                raise unknown_name_error("variable", node.name, self.variables.keys())
            return self.variables[node.name]
        if isinstance(node, ModuleMember):
            target = self.evaluate(node.module)
            if not isinstance(target, SimpleModule):
                raise SimpleError("Member access is only supported on imported modules.")
            namespace = target.interpreter
            if node.name in namespace.variables:
                return namespace.variables[node.name]
            if node.name in namespace.functions:
                return namespace.functions[node.name]
            candidates = set(namespace.variables) | set(namespace.functions)
            raise unknown_name_error(
                f"member of module {target.path.stem!r}", node.name, candidates
            )
        if isinstance(node, MethodCall):
            target = self.evaluate(node.target)
            args = [self.evaluate(argument) for argument in node.arguments]
            return self.invoke_method(target, node.name, args)
        if isinstance(node, ListLiteral):
            return [self.evaluate(x) for x in node.items]
        if isinstance(node, DictionaryLiteral):
            result = {}
            for key_node, value_node in node.pairs:
                key = self.evaluate(key_node)
                try:
                    result[key] = self.evaluate(value_node)
                except TypeError:
                    raise SimpleError("Dictionary keys must be hashable values.")
            return result
        if isinstance(node, Index):
            target = self.evaluate(node.target)
            key = self.evaluate(node.key)
            try:
                return target[key]
            except (KeyError, IndexError, TypeError):
                raise SimpleError(f"Cannot find key or index {key!r}.")
        if isinstance(node, BuiltinCall):
            args = [self.evaluate(argument) for argument in node.arguments]
            return self.invoke_builtin(node.name, args)
        if isinstance(node, Length):
            value = self.evaluate(node.value)
            if not isinstance(value, (list, str, dict)):
                raise SimpleError("length expects a list, dictionary, or text value.")
            return len(value)
        if isinstance(node, Unary):
            value = self.evaluate(node.right)
            if node.op == "not":
                return not value
            try:
                return -value
            except TypeError as error:
                raise unary_type_error(node.op, value) from error
        if isinstance(node, Binary):
            left = self.evaluate(node.left)
            if node.op == "and" and not left: return False
            if node.op == "or" and left: return True
            right = self.evaluate(node.right)
            ops = {
                "+": lambda: left + right, "-": lambda: left - right,
                "*": lambda: left * right, "/": lambda: left / right,
                "%": lambda: left % right, "==": lambda: left == right,
                "!=": lambda: left != right, "<": lambda: left < right,
                ">": lambda: left > right, "<=": lambda: left <= right,
                ">=": lambda: left >= right, "and": lambda: bool(left and right),
                "or": lambda: bool(left or right),
            }
            try:
                return ops[node.op]()
            except ZeroDivisionError:
                raise SimpleError("Cannot divide by zero.")
            except TypeError as error:
                raise operation_type_error(left, node.op, right) from error
            except KeyError:
                raise SimpleError(f"Invalid operation: {left!r} {node.op} {right!r}")
        raise SimpleError("Internal error: unknown expression.")

    def invoke_function(self, call, argument_values=None):
        owner = self
        parts = call.name.split(".")
        for module_name in parts[:-1]:
            module = owner.variables.get(module_name)
            if not isinstance(module, SimpleModule):
                raise SimpleError(f"Unknown module: {module_name}")
            owner = module.interpreter
        function_name = parts[-1]
        if function_name not in owner.functions:
            prefix = ".".join(parts[:-1])
            candidates = (
                [f"{prefix}.{candidate}" for candidate in owner.functions]
                if prefix else owner.functions.keys()
            )
            raise unknown_name_error("function", call.name, candidates)
        values = list(argument_values) if argument_values is not None else [self.evaluate(argument) for argument in call.arguments]
        definition = owner.functions[function_name]
        if isinstance(definition, LibraryFunction):
            return owner.run_library_function(definition.name, values)
        if len(values) != len(definition.parameters):
            error = argument_count_error(
                f"Function {call.name}()", len(definition.parameters),
                len(definition.parameters), len(values)
            )
            error.args = (str(error) + f"\nExpected parameters: {', '.join(definition.parameters) or '(none)'}.",)
            raise error
        previous_variables = owner.variables
        previous_types = owner.variable_types
        previous_loop_depth = owner.loop_depth
        owner.loop_depth = 0
        owner.variables = dict(previous_variables)
        owner.variable_types = dict(previous_types)
        frame_arguments = dict(zip(definition.parameters, values))
        owner.call_stack.append({"name": call.name, "arguments": frame_arguments})
        try:
            for parameter, value in frame_arguments.items():
                owner.variables[parameter] = value
            owner.function_depth += 1
            try:
                owner.execute_block(definition.body)
            except ReturnSignal as result:
                return result.value
            finally:
                owner.function_depth -= 1
            return None
        finally:
            owner.call_stack.pop()
            owner.variables = previous_variables
            owner.variable_types = previous_types
            owner.loop_depth = previous_loop_depth

    @staticmethod
    def read_input(name, kind, prompt, minimum=None, maximum=None, required=False, choices=None):
        if not isinstance(prompt, str):
            raise SimpleError("The input prompt must be text.")
        if not isinstance(required, bool):
            raise SimpleError("The required input setting must be true or false.")
        if kind == "user":
            while True:
                value = input(prompt)
                if required and not value.strip():
                    print(f"{name.capitalize()} is required. Please enter a value.")
                    continue
                return value
        if kind == "choice":
            if required:
                raise SimpleError("Required text validation cannot be combined with choice input.")
            if not isinstance(choices, list) or not choices:
                raise SimpleError(f"Choices for {name!r} must be a non-empty list.")
            if not all(isinstance(option, str) and option.strip() for option in choices):
                raise SimpleError(f"Every choice for {name!r} must be non-empty text.")
            while True:
                for index, option in enumerate(choices, 1):
                    print(f"{index}. {option}")
                raw = input(prompt).strip()
                try:
                    selected = int(raw)
                except ValueError:
                    selected = 0
                if raw and raw.isdigit() and 1 <= selected <= len(choices):
                    return choices[selected - 1]
                print(f"Invalid choice for {name!r}. Please enter a number from 1 to {len(choices)}.")
        if required:
            raise SimpleError("Required text validation can only be used with user input.")
        if kind != "number":
            raise SimpleError(f"Invalid input type: {kind!r}.")
        bounded = minimum is not None or maximum is not None
        if bounded:
            for label, bound in (("minimum", minimum), ("maximum", maximum)):
                if bound is not None and (
                    isinstance(bound, bool) or not isinstance(bound, (int, float))
                    or not math.isfinite(bound)
                ):
                    raise SimpleError(f"The {label} input limit for {name!r} must be a finite number.")
            if minimum is None or maximum is None:
                raise SimpleError("A numeric input range needs both a minimum and a maximum.")
            if minimum > maximum:
                raise SimpleError(f"The minimum for {name!r} cannot be greater than its maximum.")
        while True:
            raw = input(prompt)
            try:
                number = float(raw.strip())
                if not math.isfinite(number):
                    raise ValueError
            except ValueError:
                print(f"Invalid number for {name!r}. Please enter a valid number.")
                continue
            value = int(number) if number.is_integer() else number
            if bounded and value < minimum:
                print(f"{name.capitalize()} must be at least {minimum}. Please try again.")
                continue
            if bounded and value > maximum:
                print(f"{name.capitalize()} must be at most {maximum}. Please try again.")
                continue
            return value

    def execute_block(self, statements):
        for statement in statements:
            try:
                watch_snapshot = None
                if self.debugger is not None:
                    self.debugger.before_statement(statement, self)
                    watch_snapshot = self.debugger.snapshot_watches(self)
                self.execute(statement)
                if self.debugger is not None:
                    self.debugger.after_statement(statement, self, watch_snapshot)
            except SimpleError as error:
                located = add_source_location(
                    error, self.current_file, getattr(statement, "line", None)
                )
                if located is error:
                    raise
                raise located from error

    def execute(self, statement):
        if isinstance(statement, ImportModule):
            requested = statement.name
            alias = statement.alias or Path(requested).stem
            builtin_module = self.create_builtin_module(requested)
            if builtin_module is not None:
                if alias in self.variables:
                    existing = self.variables[alias]
                    if isinstance(existing, SimpleModule) and existing.path == builtin_module.path:
                        return
                    raise SimpleError(f"Cannot import module as {alias!r}: that name is already in use.")
                self.variables[alias] = builtin_module
                self.imported_modules.add(builtin_module.path)
                return
            module_path = Path(requested)
            if module_path.suffix == "":
                module_path = module_path.with_suffix(".simple")
            resolved = self.resolve_path(module_path)
            if alias in self.variables:
                existing = self.variables[alias]
                if isinstance(existing, SimpleModule) and existing.path == resolved:
                    return
                raise SimpleError(f"Cannot import module as {alias!r}: that name is already in use.")
            if not resolved.is_file():
                raise SimpleError(f"Module not found: {resolved.name} (looked in {resolved.parent})")
            module = self.module_cache.get(resolved)
            if module is None:
                module_interpreter = Interpreter(
                    max_loop_iterations=self.max_loop_iterations,
                    current_file=resolved,
                    module_cache=self.module_cache,
                )
                module = SimpleModule(resolved, module_interpreter, True)
                # Cache before executing so circular imports can see the partial namespace.
                self.module_cache[resolved] = module
                try:
                    module_source = resolved.read_text(encoding="utf-8")
                    module_tree = Parser(Lexer().tokenize(module_source)).parse()
                    module_interpreter.execute_block(module_tree)
                    module.loading = False
                except Exception:
                    self.module_cache.pop(resolved, None)
                    raise
            self.variables[alias] = module
            self.imported_modules.add(resolved)
        elif isinstance(statement, ReadFile):
            path_value = self.evaluate(statement.path)
            path = self.resolve_path(path_value)
            try:
                self.variables[statement.name] = path.read_text(encoding="utf-8")
                self.variable_types.pop(statement.name, None)
            except OSError as error:
                raise SimpleError(f"Could not read file {str(path)!r}: {error}")
        elif isinstance(statement, WriteFile):
            content = self.evaluate(statement.content)
            path_value = self.evaluate(statement.path)
            path = self.resolve_path(path_value)
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                mode = "a" if statement.append else "w"
                with path.open(mode, encoding="utf-8") as file:
                    file.write(str(content))
            except OSError as error:
                raise SimpleError(f"Could not write file {str(path)!r}: {error}")
        elif isinstance(statement, TryExcept):
            try:
                self.execute_block(statement.body)
            except (SimpleError, OSError, ZeroDivisionError, ValueError, TypeError) as error:
                if statement.error_name:
                    self.variables[statement.error_name] = str(error)
                self.execute_block(statement.handler)
                if statement.error_name:
                    self.variables.pop(statement.error_name, None)
        elif isinstance(statement, FunctionDefinition):
            if statement.name in self.functions:
                raise SimpleError(f"Function already defined: {statement.name}")
            self.functions[statement.name] = statement
        elif isinstance(statement, CallFunction):
            self.invoke_function(statement)
        elif isinstance(statement, ExpressionStatement):
            self.evaluate(statement.value)
        elif isinstance(statement, Return):
            if self.function_depth == 0:
                raise SimpleError("'return' can only be used inside a function.")
            raise ReturnSignal(self.evaluate(statement.value) if statement.value is not None else None)
        elif isinstance(statement, Break):
            if self.loop_depth == 0:
                raise SimpleError("'break' can only be used inside a loop.")
            raise BreakSignal()
        elif isinstance(statement, Continue):
            if self.loop_depth == 0:
                raise SimpleError("'continue' can only be used inside a loop.")
            raise ContinueSignal()
        elif isinstance(statement, CreateVariable):
            if statement.name in self.variables:
                raise SimpleError(f"Variable already exists: {statement.name}")
            value = self.evaluate(statement.value)
            if not self.type_matches(value, statement.declared_type):
                raise declared_type_error(statement.name, statement.declared_type, value)
            self.variables[statement.name] = value
            self.variable_types[statement.name] = statement.declared_type
        elif isinstance(statement, SetVariable):
            value = self.evaluate(statement.value)
            self.check_declared_type(statement.name, value)
            self.variables[statement.name] = value
        elif isinstance(statement, SetIndex):
            if statement.name not in self.variables:
                raise unknown_name_error("variable", statement.name, self.variables.keys())
            target = self.variables[statement.name]
            if not isinstance(target, dict):
                raise SimpleError(f"Variable {statement.name!r} is not a dictionary.")
            key = self.evaluate(statement.key)
            value = self.evaluate(statement.value)
            try:
                target[key] = value
            except TypeError:
                raise SimpleError("Dictionary keys must be hashable values.")
        elif isinstance(statement, ChangeVariable):
            if statement.name not in self.variables:
                raise unknown_name_error("variable", statement.name, self.variables.keys())
            amount = self.evaluate(statement.value)
            current = self.variables[statement.name]
            try:
                if statement.op == "+": updated = current + amount
                elif statement.op == "-": updated = current - amount
                elif statement.op == "*": updated = current * amount
                elif statement.op == "/":
                    if amount == 0: raise SimpleError("Cannot divide by zero.")
                    updated = current / amount
                else:
                    raise SimpleError(f"Unknown assignment operator: {statement.op}")
            except TypeError as error:
                raise operation_type_error(current, statement.op, amount) from error
            self.check_declared_type(statement.name, updated)
            self.variables[statement.name] = updated
        elif isinstance(statement, Show):
            print(self.evaluate(statement.value))
        elif isinstance(statement, Input):
            prompt = self.evaluate(statement.prompt)
            minimum = self.evaluate(statement.minimum) if statement.minimum is not None else None
            maximum = self.evaluate(statement.maximum) if statement.maximum is not None else None
            choices = self.evaluate(statement.choices) if statement.choices is not None else None
            while True:
                value = self.read_input(statement.name, statement.kind, prompt, minimum, maximum, statement.required, choices)
                if statement.validator:
                    definition = self.functions.get(statement.validator)
                    if definition is None or not definition.validation:
                        raise SimpleError(f"{statement.validator!r} is not a defined validation function.")
                    result = self.invoke_function(CallFunction(statement.validator, []), [value])
                    if not isinstance(result, bool):
                        raise SimpleError(f"Validation function {statement.validator!r} must return true or false.")
                    if not result:
                        message = self.evaluate(statement.error_message) if statement.error_message is not None else f"Invalid {statement.name}. Please try again."
                        if not isinstance(message, str):
                            raise SimpleError("A validation failure message must be text.")
                        print(message)
                        continue
                self.check_declared_type(statement.name, value)
                break
            self.variables[statement.name] = value
            self.variable_types.pop(statement.name, None)
        elif isinstance(statement, If):
            if self.evaluate(statement.condition):
                self.execute_block(statement.body)
            else:
                self.execute_block(statement.else_body)
        elif isinstance(statement, ListOperation):
            if statement.name not in self.variables:
                raise SimpleError(f"Unknown list: {statement.name}")
            target = self.variables[statement.name]
            if not isinstance(target, (list, dict)):
                raise SimpleError(f"Variable {statement.name!r} is not a list or dictionary.")
            value = self.evaluate(statement.value)
            if statement.operation == "add":
                if not isinstance(target, list):
                    raise SimpleError("Use 'set dictionary[key] to value' to add or update a dictionary entry.")
                target.append(value)
            elif statement.operation == "insert":
                if not isinstance(target, list):
                    raise SimpleError("Insert can only be used with a list.")
                index = self.evaluate(statement.index)
                if not isinstance(index, int):
                    raise SimpleError("A list insertion index must be a whole number.")
                if index < 0 or index > len(target):
                    raise SimpleError(f"List insertion index {index} is out of range.")
                target.insert(index, value)
            else:
                if isinstance(target, dict):
                    if value not in target:
                        raise SimpleError(f"Cannot remove key {value!r}: it is not in {statement.name}.")
                    del target[value]
                else:
                    try:
                        target.remove(value)
                    except ValueError:
                        raise SimpleError(f"Cannot remove {value!r}: it is not in {statement.name}.")
        elif isinstance(statement, While):
            count = 0
            self.loop_depth += 1
            try:
                while self.evaluate(statement.condition):
                    if count >= self.max_loop_iterations:
                        raise SimpleError("Loop safety limit reached (100,000 iterations).")
                    count += 1
                    try:
                        self.execute_block(statement.body)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break
            finally:
                self.loop_depth -= 1
        elif isinstance(statement, ForEach):
            values = self.evaluate(statement.iterable)
            if not isinstance(values, (list, str)):
                raise SimpleError("A for-each loop needs a list or text value.")
            had_value = statement.name in self.variables
            old_value = self.variables.get(statement.name)
            had_type = statement.name in self.variable_types
            old_type = self.variable_types.get(statement.name)
            self.loop_depth += 1
            try:
                for index, value in enumerate(list(values)):
                    if index >= self.max_loop_iterations:
                        raise SimpleError("Loop safety limit reached (100,000 iterations).")
                    self.variables[statement.name] = value
                    self.variable_types.pop(statement.name, None)
                    try:
                        self.execute_block(statement.body)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break
            finally:
                self.loop_depth -= 1
                if had_value:
                    self.variables[statement.name] = old_value
                else:
                    self.variables.pop(statement.name, None)
                if had_type:
                    self.variable_types[statement.name] = old_type
                else:
                    self.variable_types.pop(statement.name, None)
        elif isinstance(statement, DoWhile):
            count = 0
            self.loop_depth += 1
            try:
                while True:
                    if count >= self.max_loop_iterations:
                        raise SimpleError("Loop safety limit reached (100,000 iterations).")
                    count += 1
                    try:
                        self.execute_block(statement.body)
                    except ContinueSignal:
                        pass
                    except BreakSignal:
                        break
                    if not self.evaluate(statement.condition):
                        break
            finally:
                self.loop_depth -= 1
        elif isinstance(statement, RepeatUntil):
            count = 0
            self.loop_depth += 1
            try:
                while not self.evaluate(statement.condition):
                    if count >= self.max_loop_iterations:
                        raise SimpleError("Loop safety limit reached (100,000 iterations).")
                    count += 1
                    try:
                        self.execute_block(statement.body)
                    except ContinueSignal:
                        continue
                    except BreakSignal:
                        break
            finally:
                self.loop_depth -= 1



# SIMPLE portable bytecode compiler.
BYTECODE_FORMAT = "SIMPLE_BYTECODE"
BYTECODE_VERSION = 11


def encode_node(value):
    """Convert AST values into safe, JSON-compatible bytecode data."""
    if is_dataclass(value):
        return {
            "__node__": type(value).__name__,
            "fields": {field.name: encode_node(getattr(value, field.name))
                       for field in fields(value)}
        }
    if isinstance(value, list):
        return [encode_node(item) for item in value]
    if isinstance(value, tuple):
        return {"__tuple__": [encode_node(item) for item in value]}
    return value


def decode_node(value):
    """Rebuild AST nodes from bytecode, allowing only known SIMPLE node types."""
    if isinstance(value, list):
        return [decode_node(item) for item in value]
    if isinstance(value, dict):
        if "__tuple__" in value:
            return tuple(decode_node(item) for item in value["__tuple__"])
        if "__node__" in value:
            node_name = value["__node__"]
            node_class = AST_NODE_TYPES.get(node_name)
            if node_class is None:
                raise SimpleError(f"Invalid bytecode: unknown instruction {node_name!r}.")
            raw_fields = value.get("fields", {})
            expected = {field.name for field in fields(node_class)}
            if set(raw_fields) != expected:
                raise SimpleError(f"Invalid bytecode: incorrect fields for {node_name}.")
            arguments = {name: decode_node(item) for name, item in raw_fields.items()}
            return node_class(**arguments)
        return {key: decode_node(item) for key, item in value.items()}
    return value


AST_NODE_TYPES = {
    cls.__name__: cls
    for cls in (
        Number, String, Boolean, Variable, ListLiteral, Unary, Binary,
        SetVariable, CreateVariable, ChangeVariable, Show, Input, If, RepeatUntil,
        While, ForEach, ListOperation, Length, DictionaryLiteral, Index,
        SetIndex, BuiltinCall, ReadFile, WriteFile, ImportModule, ModuleMember,
        MethodCall, ExpressionStatement, TryExcept,
        FunctionDefinition, CallFunction, Return, Break, Continue, DoWhile
    )
}


class Compiler:
    """Compile SIMPLE into stack bytecode, retaining AST fallback for advanced nodes."""

    def __init__(self):
        self.instructions = []
        self.loop_stack = []
        self.current_line = None

    def emit(self, opcode, operand=None):
        item = {"opcode": opcode}
        if operand is not None:
            item["operand"] = operand
        if self.current_line is not None:
            item["line"] = self.current_line
        self.instructions.append(item)
        return len(self.instructions) - 1

    def patch(self, position, target):
        self.instructions[position]["operand"] = target

    def compile_expression(self, node):
        if isinstance(node, Number):
            self.emit("PUSH_CONST", node.value)
        elif isinstance(node, String):
            self.emit("PUSH_CONST", node.value)
        elif isinstance(node, Boolean):
            self.emit("PUSH_CONST", node.value)
        elif isinstance(node, Variable):
            self.emit("LOAD", node.name)
        elif isinstance(node, Unary):
            self.compile_expression(node.right)
            self.emit("UNARY", node.op)
        elif isinstance(node, Binary):
            if node.op in ("and", "or"):
                # Keep logical short-circuit semantics exactly as in the interpreter.
                self.emit("EVAL_AST", encode_node(node))
            else:
                self.compile_expression(node.left)
                self.compile_expression(node.right)
                self.emit("BINARY", node.op)
        elif isinstance(node, ListLiteral):
            for item in node.items:
                self.compile_expression(item)
            self.emit("MAKE_LIST", len(node.items))
        elif isinstance(node, DictionaryLiteral):
            for key, value in node.pairs:
                self.compile_expression(key)
                self.compile_expression(value)
            self.emit("MAKE_DICT", len(node.pairs))
        elif isinstance(node, Index):
            self.compile_expression(node.target)
            self.compile_expression(node.key)
            self.emit("INDEX")
        elif isinstance(node, ModuleMember):
            self.compile_expression(node.module)
            self.emit("GET_MEMBER", node.name)
        elif isinstance(node, Length):
            self.compile_expression(node.value)
            self.emit("LENGTH")
        elif isinstance(node, MethodCall):
            self.compile_expression(node.target)
            for argument in node.arguments:
                self.compile_expression(argument)
            self.emit("METHOD_CALL", {"name": node.name, "argc": len(node.arguments)})
        elif isinstance(node, BuiltinCall):
            for argument in node.arguments:
                self.compile_expression(argument)
            self.emit("BUILTIN", {"name": node.name, "argc": len(node.arguments)})
        elif isinstance(node, CallFunction):
            for argument in node.arguments:
                self.compile_expression(argument)
            self.emit("CALL", {"name": node.name, "argc": len(node.arguments), "discard": False})
        else:
            self.emit("EVAL_AST", encode_node(node))

    def compile_statement(self, node):
        if isinstance(node, Show):
            self.compile_expression(node.value)
            self.emit("PRINT")
        elif isinstance(node, Input):
            if node.validator:
                self.emit("EXECUTE_AST", encode_node(node))
                return
            self.compile_expression(node.prompt)
            bounded = node.minimum is not None or node.maximum is not None
            if bounded:
                self.compile_expression(node.minimum)
                self.compile_expression(node.maximum)
            if node.kind == "choice":
                self.compile_expression(node.choices)
            operand = {"name": node.name, "kind": node.kind, "bounded": bounded, "required": node.required}
            if node.kind == "choice":
                operand["choice"] = True
            self.emit("INPUT", operand)
        elif isinstance(node, ImportModule):
            self.emit("IMPORT_MODULE", {"name": node.name, "alias": node.alias})
        elif isinstance(node, SetVariable):
            self.compile_expression(node.value)
            self.emit("STORE", node.name)
        elif isinstance(node, CreateVariable):
            self.compile_expression(node.value)
            self.emit("DECLARE", {"name": node.name, "type": node.declared_type})
        elif isinstance(node, ChangeVariable):
            self.emit("LOAD", node.name)
            self.compile_expression(node.value)
            self.emit("BINARY", node.op)
            self.emit("STORE", node.name)
        elif isinstance(node, SetIndex):
            self.compile_expression(node.key)
            self.compile_expression(node.value)
            self.emit("SET_INDEX", node.name)
        elif isinstance(node, ListOperation):
            self.compile_expression(node.value)
            if node.operation == "insert":
                self.compile_expression(node.index)
            self.emit("LIST_OPERATION", {"operation": node.operation, "name": node.name})
        elif isinstance(node, ExpressionStatement) and isinstance(node.value, MethodCall):
            self.compile_expression(node.value)
            self.emit("POP")
        elif isinstance(node, If):
            self.compile_expression(node.condition)
            false_jump = self.emit("JUMP_IF_FALSE", -1)
            self.compile_block(node.body)
            if node.else_body:
                end_jump = self.emit("JUMP", -1)
                self.patch(false_jump, len(self.instructions))
                self.compile_block(node.else_body)
                self.patch(end_jump, len(self.instructions))
            else:
                self.patch(false_jump, len(self.instructions))
        elif isinstance(node, While):
            loop_start = len(self.instructions)
            self.compile_expression(node.condition)
            exit_jump = self.emit("JUMP_IF_FALSE", -1)
            context = {"kind": "while", "breaks": [], "continue_target": loop_start}
            self.loop_stack.append(context)
            self.compile_block(node.body)
            self.loop_stack.pop()
            self.emit("JUMP", loop_start)
            loop_end = len(self.instructions)
            self.patch(exit_jump, loop_end)
            for position in context["breaks"]:
                self.patch(position, loop_end)
        elif isinstance(node, ForEach):
            self.compile_expression(node.iterable)
            start_position = self.emit("ITER_START", {"name": node.name, "exit": -1})
            next_position = self.emit("ITER_NEXT", {"name": node.name, "exit": -1})
            context = {"kind": "foreach", "breaks": [], "continue_target": next_position}
            self.loop_stack.append(context)
            self.compile_block(node.body)
            self.loop_stack.pop()
            self.emit("JUMP", next_position)
            loop_end = len(self.instructions)
            self.instructions[start_position]["operand"]["exit"] = loop_end
            self.instructions[next_position]["operand"]["exit"] = loop_end
            for position in context["breaks"]:
                self.patch(position, loop_end)
        elif isinstance(node, Break):
            if not self.loop_stack:
                raise SimpleError(f"Line {self.current_line}: 'break' can only be used inside a loop.")
            context = self.loop_stack[-1]
            if context["kind"] == "foreach":
                self.emit("ITER_STOP")
            context["breaks"].append(self.emit("JUMP", -1))
        elif isinstance(node, Continue):
            if not self.loop_stack:
                raise SimpleError(f"Line {self.current_line}: 'continue' can only be used inside a loop.")
            self.emit("JUMP", self.loop_stack[-1]["continue_target"])
        elif isinstance(node, FunctionDefinition):
            if node.validation:
                self.emit("EXECUTE_AST", encode_node(node))
                return
            skip_body = self.emit("JUMP", -1)
            entry = len(self.instructions)
            outer_loops = self.loop_stack
            self.loop_stack = []
            self.compile_block(node.body)
            self.loop_stack = outer_loops
            finish = len(self.instructions)
            self.emit("PUSH_CONST", None)
            self.emit("RETURN")
            self.patch(skip_body, len(self.instructions))
            self.emit("DEFINE_FUNCTION", {
                "name": node.name,
                "parameters": node.parameters,
                "entry": entry,
                "finish": len(self.instructions),
            })
        elif isinstance(node, CallFunction):
            for argument in node.arguments:
                self.compile_expression(argument)
            self.emit("CALL", {"name": node.name, "argc": len(node.arguments), "discard": True})
        elif isinstance(node, Return):
            if node.value is None:
                self.emit("PUSH_CONST", None)
            else:
                self.compile_expression(node.value)
            self.emit("RETURN")
        else:
            # Preserve complete v1.0 behavior while VM support grows.
            self.emit("EXECUTE_AST", encode_node(node))

    def compile_block(self, statements):
        for statement in statements:
            previous_line = self.current_line
            self.current_line = getattr(statement, "line", previous_line)
            self.compile_statement(statement)
            self.current_line = previous_line

    def compile_source(self, source, source_name="<memory>"):
        tree = Parser(Lexer().tokenize(source)).parse()
        self.instructions = []
        self.loop_stack = []
        self.current_line = None
        self.compile_block(tree)
        self.emit("HALT")
        return {
            "format": BYTECODE_FORMAT,
            "version": BYTECODE_VERSION,
            "vm": "SIMPLE_STACK_VM",
            "source_name": Path(source_name).name if source_name != "<memory>" else source_name,
            "instructions": self.instructions,
        }

    def compile_file(self, source_path, output_path=None):
        source_path = Path(source_path).resolve()
        if not source_path.is_file():
            raise SimpleError(f"Source file not found: {source_path}")
        if output_path is None:
            output_path = source_path.with_suffix(".sbc")
        output_path = Path(output_path).resolve()
        program = self.compile_source(source_path.read_text(encoding="utf-8"), str(source_path))
        program["source_path"] = str(source_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(program, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path


def load_bytecode(bytecode_path):
    path = Path(bytecode_path).resolve()
    try:
        program = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SimpleError(f"Could not load bytecode {str(path)!r}: {error}")
    if not isinstance(program, dict) or program.get("format") != BYTECODE_FORMAT:
        raise SimpleError("This file is not a valid SIMPLE bytecode program.")
    if program.get("version") != BYTECODE_VERSION or program.get("vm") != "SIMPLE_STACK_VM":
        raise SimpleError("Unsupported bytecode. Recompile the source with this SIMPLE version.")
    instructions = program.get("instructions")
    if not isinstance(instructions, list) or not instructions:
        raise SimpleError("Invalid bytecode: missing instruction list.")
    known = {
        "HALT", "PUSH_CONST", "IMPORT_MODULE", "GET_MEMBER", "LOAD", "STORE",
        "DECLARE", "UNARY", "BINARY", "MAKE_LIST", "MAKE_DICT", "INDEX",
        "SET_INDEX", "LIST_OPERATION", "METHOD_CALL", "BUILTIN", "POP", "LENGTH",
        "PRINT", "INPUT", "JUMP", "JUMP_IF_FALSE", "ITER_START", "ITER_NEXT", "ITER_STOP",
        "DEFINE_FUNCTION", "CALL", "RETURN", "EVAL_AST", "EXECUTE_AST",
    }

    def valid_target(value):
        return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(instructions)

    for index, instruction in enumerate(instructions):
        if not isinstance(instruction, dict) or instruction.get("opcode") not in known:
            raise SimpleError(f"Invalid bytecode: unknown or malformed instruction at index {index}.")
        opcode = instruction["opcode"]
        operand = instruction.get("operand")
        if "line" in instruction and (not isinstance(instruction["line"], int) or instruction["line"] < 1):
            raise SimpleError(f"Invalid bytecode: bad source line at instruction {index}.")
        if opcode in ("JUMP", "JUMP_IF_FALSE") and not valid_target(operand):
            raise SimpleError(f"Invalid bytecode: bad jump target at instruction {index}.")
        if opcode in ("ITER_START", "ITER_NEXT"):
            if not isinstance(operand, dict) or not isinstance(operand.get("name"), str) or not valid_target(operand.get("exit")):
                raise SimpleError(f"Invalid bytecode: bad iterator operand at instruction {index}.")
        if opcode in ("METHOD_CALL", "BUILTIN", "CALL"):
            if (not isinstance(operand, dict) or not isinstance(operand.get("name"), str)
                    or not isinstance(operand.get("argc"), int) or isinstance(operand.get("argc"), bool)
                    or operand["argc"] < 0):
                raise SimpleError(f"Invalid bytecode: bad call operand at instruction {index}.")
        if opcode == "CALL" and "discard" in operand and not isinstance(operand["discard"], bool):
            raise SimpleError(f"Invalid bytecode: bad CALL discard flag at instruction {index}.")
        if opcode == "LIST_OPERATION":
            if (not isinstance(operand, dict) or operand.get("operation") not in ("add", "insert", "remove")
                    or not isinstance(operand.get("name"), str)):
                raise SimpleError(f"Invalid bytecode: bad list operation at instruction {index}.")
        if opcode == "DEFINE_FUNCTION":
            if (not isinstance(operand, dict) or not isinstance(operand.get("name"), str)
                    or not isinstance(operand.get("parameters"), list)
                    or not all(isinstance(name, str) for name in operand["parameters"])
                    or not valid_target(operand.get("entry")) or not valid_target(operand.get("finish"))):
                raise SimpleError(f"Invalid bytecode: bad function definition at instruction {index}.")
        if opcode == "IMPORT_MODULE":
            if (not isinstance(operand, dict) or not isinstance(operand.get("name"), str)
                    or (operand.get("alias") is not None and not isinstance(operand.get("alias"), str))):
                raise SimpleError(f"Invalid bytecode: bad module import at instruction {index}.")
        if opcode in ("LOAD", "STORE", "SET_INDEX", "GET_MEMBER") and not isinstance(operand, str):
            raise SimpleError(f"Invalid bytecode: bad name operand at instruction {index}.")
        if opcode == "INPUT":
            if (not isinstance(operand, dict) or not isinstance(operand.get("name"), str)
                    or not operand["name"] or operand.get("kind") not in ("user", "number", "choice")
                    or ("bounded" in operand and not isinstance(operand.get("bounded"), bool))
                    or ("required" in operand and not isinstance(operand.get("required"), bool))
                    or ("choice" in operand and not isinstance(operand.get("choice"), bool))
                    or (operand.get("bounded", False) and operand.get("kind") != "number")
                    or (operand.get("required", False) and operand.get("kind") != "user")
                    or (operand.get("choice", False) != (operand.get("kind") == "choice"))):
                raise SimpleError(f"Invalid bytecode: bad INPUT operand at instruction {index}.")
        if opcode in ("MAKE_LIST", "MAKE_DICT") and (not isinstance(operand, int) or isinstance(operand, bool) or operand < 0):
            raise SimpleError(f"Invalid bytecode: bad collection size at instruction {index}.")
    return instructions


class StackVirtualMachine:
    """Small stack machine; advanced v1.0 statements use the shared interpreter fallback."""

    def __init__(self, current_file=None):
        self.stack = []
        self.interpreter = Interpreter(current_file=current_file)
        if current_file:
            root_path = Path(current_file).resolve()
            self.interpreter.module_cache[root_path] = SimpleModule(root_path, self.interpreter, True)
        self.instructions = []
        self.ip = 0
        self.steps = 0
        self.max_steps = 1_000_000
        self.vm_functions = {}
        self.call_frames = []
        self.iterators = []
        self.last_line = None

    def _restore_iterator(self, iterator):
        name = iterator["name"]
        if iterator["had_value"]:
            self.interpreter.variables[name] = iterator["old_value"]
        else:
            self.interpreter.variables.pop(name, None)
        if iterator["had_type"]:
            self.interpreter.variable_types[name] = iterator["old_type"]
        else:
            self.interpreter.variable_types.pop(name, None)

    def pop(self):
        if not self.stack:
            raise SimpleError("Virtual machine stack underflow.")
        return self.stack.pop()

    def run(self, instructions):
        self.instructions = instructions
        while self.ip < len(self.instructions):
            self.steps += 1
            if self.steps > self.max_steps:
                raise SimpleError("Virtual machine instruction limit reached.")
            instruction = self.instructions[self.ip]
            self.ip += 1
            if not isinstance(instruction, dict):
                raise SimpleError("Invalid bytecode instruction.")
            self.last_line = instruction.get("line")
            op = instruction.get("opcode")
            arg = instruction.get("operand")

            if op == "HALT":
                if self.interpreter.current_file:
                    root_module = self.interpreter.module_cache.get(self.interpreter.current_file)
                    if root_module:
                        root_module.loading = False
                break
            elif op == "PUSH_CONST":
                self.stack.append(arg)
            elif op == "IMPORT_MODULE":
                self.interpreter.execute(ImportModule(arg["name"], arg.get("alias")))
            elif op == "GET_MEMBER":
                target = self.pop()
                if not isinstance(target, SimpleModule):
                    raise SimpleError("Member access is only supported on imported modules.")
                namespace = target.interpreter
                if arg in namespace.variables:
                    self.stack.append(namespace.variables[arg])
                elif arg in namespace.functions:
                    self.stack.append(namespace.functions[arg])
                else:
                    candidates = set(namespace.variables) | set(namespace.functions)
                    raise unknown_name_error(
                        f"member of module {target.path.stem!r}", arg, candidates
                    )
            elif op == "LOAD":
                if arg not in self.interpreter.variables:
                    raise unknown_name_error("variable", arg, self.interpreter.variables.keys())
                self.stack.append(self.interpreter.variables[arg])
            elif op == "STORE":
                value = self.pop()
                self.interpreter.check_declared_type(arg, value)
                self.interpreter.variables[arg] = value
            elif op == "DECLARE":
                value = self.pop()
                name, declared_type = arg["name"], arg["type"]
                if name in self.interpreter.variables:
                    raise SimpleError(f"Variable already exists: {name}")
                if not self.interpreter.type_matches(value, declared_type):
                    raise declared_type_error(name, declared_type, value)
                self.interpreter.variables[name] = value
                self.interpreter.variable_types[name] = declared_type
            elif op == "UNARY":
                value = self.pop()
                if arg == "not":
                    self.stack.append(not value)
                else:
                    try:
                        self.stack.append(-value)
                    except TypeError as error:
                        raise unary_type_error(arg, value) from error
            elif op == "BINARY":
                right, left = self.pop(), self.pop()
                operations = {
                    "+": lambda: left + right, "-": lambda: left - right,
                    "*": lambda: left * right, "/": lambda: left / right,
                    "%": lambda: left % right, "==": lambda: left == right,
                    "!=": lambda: left != right, "<": lambda: left < right,
                    ">": lambda: left > right, "<=": lambda: left <= right,
                    ">=": lambda: left >= right, "and": lambda: bool(left and right),
                    "or": lambda: bool(left or right),
                }
                if arg not in operations:
                    raise SimpleError(f"Unknown bytecode operation: {arg}")
                try:
                    self.stack.append(operations[arg]())
                except ZeroDivisionError:
                    raise SimpleError("Cannot divide by zero.")
                except TypeError as error:
                    raise operation_type_error(left, arg, right) from error
                except KeyError as error:
                    raise SimpleError(f"Invalid operation: {left!r} {arg} {right!r}") from error
            elif op == "MAKE_LIST":
                count = int(arg)
                values = self.stack[-count:] if count else []
                if count:
                    del self.stack[-count:]
                self.stack.append(list(values))
            elif op == "MAKE_DICT":
                count = int(arg)
                values = self.stack[-count * 2:] if count else []
                if count:
                    del self.stack[-count * 2:]
                result = {}
                try:
                    for index in range(0, len(values), 2):
                        result[values[index]] = values[index + 1]
                except TypeError:
                    raise SimpleError("Dictionary keys must be hashable values.")
                self.stack.append(result)
            elif op == "INDEX":
                key, target = self.pop(), self.pop()
                try:
                    self.stack.append(target[key])
                except (KeyError, IndexError, TypeError):
                    raise SimpleError(f"Cannot find key or index {key!r}.")
            elif op == "SET_INDEX":
                value, key = self.pop(), self.pop()
                if arg not in self.interpreter.variables:
                    raise unknown_name_error("variable", arg, self.interpreter.variables.keys())
                target = self.interpreter.variables[arg]
                if not isinstance(target, dict):
                    raise SimpleError(f"Variable {arg!r} is not a dictionary.")
                try:
                    target[key] = value
                except TypeError:
                    raise SimpleError("Dictionary keys must be hashable values.")
            elif op == "LIST_OPERATION":
                operation, name = arg["operation"], arg["name"]
                index = self.pop() if operation == "insert" else None
                value = self.pop()
                if name not in self.interpreter.variables:
                    raise SimpleError(f"Unknown list: {name}")
                target = self.interpreter.variables[name]
                if not isinstance(target, (list, dict)):
                    raise SimpleError(f"Variable {name!r} is not a list or dictionary.")
                if operation == "add":
                    if not isinstance(target, list):
                        raise SimpleError("Use 'set dictionary[key] to value' to add or update a dictionary entry.")
                    target.append(value)
                elif operation == "insert":
                    if not isinstance(target, list):
                        raise SimpleError("Insert can only be used with a list.")
                    if not isinstance(index, int):
                        raise SimpleError("A list insertion index must be a whole number.")
                    if index < 0 or index > len(target):
                        raise SimpleError(f"List insertion index {index} is out of range.")
                    target.insert(index, value)
                elif operation == "remove":
                    if isinstance(target, dict):
                        if value not in target:
                            raise SimpleError(f"Cannot remove key {value!r}: it is not in {name}.")
                        del target[value]
                    else:
                        try:
                            target.remove(value)
                        except ValueError:
                            raise SimpleError(f"Cannot remove {value!r}: value not found.")
                else:
                    raise SimpleError(f"Unknown list operation: {operation}")
            elif op == "METHOD_CALL":
                argc = int(arg["argc"])
                values = self.stack[-argc:] if argc else []
                if argc:
                    del self.stack[-argc:]
                target = self.pop()
                self.stack.append(self.interpreter.invoke_method(target, arg["name"], values))
            elif op == "BUILTIN":
                argc = int(arg["argc"])
                values = self.stack[-argc:] if argc else []
                if argc:
                    del self.stack[-argc:]
                self.stack.append(self.interpreter.invoke_builtin(arg["name"], values))
            elif op == "POP":
                self.pop()
            elif op == "LENGTH":
                value = self.pop()
                if not isinstance(value, (list, dict, str)):
                    raise SimpleError("length expects a list, dictionary, or text value.")
                self.stack.append(len(value))
            elif op == "PRINT":
                print(self.pop())
            elif op == "INPUT":
                if arg.get("choice", False):
                    choices = self.pop()
                    minimum = maximum = None
                elif arg.get("bounded", False):
                    choices = None
                    maximum = self.pop()
                    minimum = self.pop()
                else:
                    minimum = maximum = None
                    choices = None
                prompt = self.pop()
                value = self.interpreter.read_input(arg["name"], arg["kind"], prompt, minimum, maximum, arg.get("required", False), choices)
                self.interpreter.check_declared_type(arg["name"], value)
                self.interpreter.variables[arg["name"]] = value
                self.interpreter.variable_types.pop(arg["name"], None)
            elif op == "JUMP":
                self.ip = int(arg)
            elif op == "JUMP_IF_FALSE":
                if not self.pop():
                    self.ip = int(arg)
            elif op == "ITER_START":
                values = self.pop()
                if not isinstance(values, (list, str)):
                    raise SimpleError("A for-each loop needs a list or text value.")
                name = arg["name"]
                if not values:
                    self.ip = int(arg["exit"])
                else:
                    self.iterators.append({
                        "name": name,
                        "values": list(values),
                        "index": 0,
                        "iterations": 0,
                        "had_value": name in self.interpreter.variables,
                        "old_value": self.interpreter.variables.get(name),
                        "had_type": name in self.interpreter.variable_types,
                        "old_type": self.interpreter.variable_types.get(name),
                    })
            elif op == "ITER_NEXT":
                if not self.iterators:
                    raise SimpleError("Invalid bytecode: iterator stack is empty.")
                iterator = self.iterators[-1]
                if iterator["index"] >= len(iterator["values"]):
                    self._restore_iterator(self.iterators.pop())
                    self.ip = int(arg["exit"])
                else:
                    if iterator["iterations"] >= self.interpreter.max_loop_iterations:
                        raise SimpleError("Loop safety limit reached (100,000 iterations).")
                    name = iterator["name"]
                    self.interpreter.variables[name] = iterator["values"][iterator["index"]]
                    self.interpreter.variable_types.pop(name, None)
                    iterator["index"] += 1
                    iterator["iterations"] += 1
            elif op == "ITER_STOP":
                if not self.iterators:
                    raise SimpleError("Invalid bytecode: iterator stack is empty.")
                self._restore_iterator(self.iterators.pop())
            elif op == "DEFINE_FUNCTION":
                name = arg["name"]
                if name in self.vm_functions:
                    raise SimpleError(f"Function already defined: {name}")
                self.vm_functions[name] = {
                    "parameters": list(arg["parameters"]),
                    "entry": int(arg["entry"]),
                    "finish": int(arg["finish"]),
                }
            elif op == "CALL":
                name, argc = arg["name"], int(arg["argc"])
                if name not in self.vm_functions:
                    if "." in name:
                        module_name, function_name = name.split(".", 1)
                        module = self.interpreter.variables.get(module_name)
                        if isinstance(module, SimpleModule):
                            values = self.stack[-argc:] if argc else []
                            if argc:
                                del self.stack[-argc:]
                            result = module.interpreter.invoke_function(
                                CallFunction(function_name, []), argument_values=values
                            )
                            if not arg.get("discard", False):
                                self.stack.append(result)
                            continue
                    raise unknown_name_error("function", name, self.vm_functions.keys())
                definition = self.vm_functions[name]
                parameters = definition["parameters"]
                if argc != len(parameters):
                    error = argument_count_error(
                        f"Function {name}()", len(parameters), len(parameters), argc
                    )
                    error.args = (str(error) + f"\nExpected parameters: {', '.join(parameters) or '(none)'}.",)
                    raise error
                values = self.stack[-argc:] if argc else []
                if argc:
                    del self.stack[-argc:]
                frame = {
                    "return_ip": self.ip,
                    "variables": self.interpreter.variables,
                    "variable_types": self.interpreter.variable_types,
                    "stack_size": len(self.stack),
                    "function_depth": self.interpreter.function_depth,
                    "iterator_depth": len(self.iterators),
                    "discard": bool(arg.get("discard", False)),
                    "name": name,
                }
                self.call_frames.append(frame)
                self.interpreter.variables = dict(frame["variables"])
                self.interpreter.variable_types = dict(frame["variable_types"])
                for parameter, value in zip(parameters, values):
                    self.interpreter.variables[parameter] = value
                self.interpreter.function_depth += 1
                self.ip = definition["entry"]
            elif op == "RETURN":
                if not self.call_frames:
                    raise SimpleError("'return' can only be used inside a function.")
                value = self.pop()
                frame = self.call_frames.pop()
                while len(self.iterators) > frame["iterator_depth"]:
                    self._restore_iterator(self.iterators.pop())
                self.interpreter.variables = frame["variables"]
                self.interpreter.variable_types = frame["variable_types"]
                self.interpreter.function_depth = frame["function_depth"]
                del self.stack[frame["stack_size"]:]
                self.ip = frame["return_ip"]
                if not frame["discard"]:
                    self.stack.append(value)
            elif op == "EVAL_AST":
                self.stack.append(self.interpreter.evaluate(decode_node(arg)))
            elif op == "EXECUTE_AST":
                try:
                    self.interpreter.execute(decode_node(arg))
                except ReturnSignal as result:
                    if not self.call_frames:
                        raise SimpleError("'return' can only be used inside a function.")
                    frame = self.call_frames.pop()
                    while len(self.iterators) > frame["iterator_depth"]:
                        self._restore_iterator(self.iterators.pop())
                    self.interpreter.variables = frame["variables"]
                    self.interpreter.variable_types = frame["variable_types"]
                    self.interpreter.function_depth = frame["function_depth"]
                    del self.stack[frame["stack_size"]:]
                    self.ip = frame["return_ip"]
                    if not frame["discard"]:
                        self.stack.append(result.value)
            else:
                raise SimpleError(f"Unknown bytecode opcode: {op!r}")
        if self.call_frames:
            raise SimpleError("Virtual machine stopped while a function was still running.")
        if self.iterators:
            raise SimpleError("Virtual machine stopped while a loop was still running.")
        if self.stack:
            raise SimpleError("Virtual machine finished with an unexpected non-empty stack.")
        return self.interpreter


def run_debug(source, filename):
    """Run source with the interactive tree-walking interpreter debugger."""
    tokens = Lexer().tokenize(source)
    tree = Parser(tokens).parse()
    interpreter = Interpreter(current_file=filename)
    interpreter.debugger = SimpleDebugger(source.splitlines())
    if filename:
        root_path = Path(filename).resolve()
        interpreter.module_cache[root_path] = SimpleModule(root_path, interpreter, True)
    print("=== SIMPLE v1.8.5 DEBUGGER ===")
    print("Commands: step, next, continue, variables, watch <variable>, unwatch <variable>, watches, set <name> to <value>, create <type> <name> = <value>, delete <name>, stack, where, break <line> [when <condition>], clear <line>, breakpoints, quit")
    try:
        interpreter.execute_block(tree)
    except DebugQuitSignal:
        print("\n=== DEBUGGING STOPPED ===")
        return
    print("\n=== PROGRAM FINISHED ===")


def run(source, filename=None):
    tokens = Lexer().tokenize(source)
    tree = Parser(tokens).parse()
    interpreter = Interpreter(current_file=filename)
    if filename:
        root_path = Path(filename).resolve()
        root_module = SimpleModule(root_path, interpreter, True)
        interpreter.module_cache[root_path] = root_module
        try:
            interpreter.execute_block(tree)
            root_module.loading = False
        except Exception:
            interpreter.module_cache.pop(root_path, None)
            raise
    else:
        interpreter.execute_block(tree)


def run_bytecode(filename):
    instructions = load_bytecode(filename)
    source_origin = Path(filename).resolve()
    try:
        metadata = json.loads(Path(filename).read_text(encoding="utf-8"))
        if metadata.get("source_path"):
            candidate = Path(metadata["source_path"])
            if candidate.is_file():
                source_origin = candidate.resolve()
    except (OSError, json.JSONDecodeError):
        pass
    vm = StackVirtualMachine(current_file=source_origin)
    try:
        vm.run(instructions)
    except SimpleError as error:
        located = add_source_location(
            error, vm.interpreter.current_file, vm.last_line
        )
        if located is error:
            raise
        raise located from error


def main():
    args = sys.argv[1:]
    if not args:
        print("SIMPLE programming language")
        print("Usage:")
        print("  python simple.py <program.simple>")
        print("  python simple.py compile <program.simple> [output.sbc]")
        print("  python simple.py run <program.sbc>")
        print("  python simple.py debug <program.simple>")
        print("  python simple.py disassemble <program.sbc>")
        raise SystemExit(2)

    try:
        if args[0] == "compile":
            if len(args) not in (2, 3):
                print("Usage: python simple.py compile <program.simple> [output.sbc]")
                raise SystemExit(2)
            output = Compiler().compile_file(
                args[1], args[2] if len(args) == 3 else None
            )
            print(f"Compiled successfully: {output}")
            print(f"Bytecode version: {BYTECODE_VERSION} (SIMPLE_STACK_VM)")
        elif args[0] == "disassemble":
            if len(args) != 2:
                print("Usage: python simple.py disassemble <program.sbc>")
                raise SystemExit(2)
            instructions = load_bytecode(args[1])
            print(f"SIMPLE bytecode v{BYTECODE_VERSION}: {args[1]}")
            for index, instruction in enumerate(instructions):
                line = instruction.get("line", "-")
                operand = instruction.get("operand", "")
                suffix = f" {operand!r}" if "operand" in instruction else ""
                print(f"{index:04d}  line {str(line):>4}  {instruction['opcode']}{suffix}")
        elif args[0] == "run":
            if len(args) != 2:
                print("Usage: python simple.py run <program.sbc>")
                raise SystemExit(2)
            run_bytecode(args[1])
        elif args[0] == "debug":
            if len(args) != 2:
                print("Usage: python simple.py debug <program.simple>")
                raise SystemExit(2)
            source_path = Path(args[1])
            source = source_path.read_text(encoding="utf-8")
            try:
                run_debug(source, filename=source_path)
            except SimpleError as error:
                print(f"\n[DEBUG ERROR] {error}", file=sys.stderr)
                raise SystemExit(1)
        elif len(args) == 1:
            filename = args[0]
            source_path = Path(filename)
            run(source_path.read_text(encoding="utf-8"), filename=filename)
        else:
            print("Unknown command.")
            print("Use: python simple.py <program.simple>")
            print(" or: python simple.py compile <program.simple> [output.sbc]")
            print(" or: python simple.py run <program.sbc>")
            print(" or: python simple.py debug <program.simple>")
            print(" or: python simple.py disassemble <program.sbc>")
            raise SystemExit(2)
    except (OSError, SimpleError) as error:
        print(f"SIMPLE error: {error}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
