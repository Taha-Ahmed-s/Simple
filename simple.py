"""
SIMPLE v0.8 — a tiny, from-scratch interpreter.
Supports functions, return values, conditions, while/for-each loops, list operations, and basic types.
"""

from dataclasses import dataclass
import sys


@dataclass
class Token:
    kind: str
    value: object
    line: int
    column: int


class SimpleError(Exception):
    pass


class Lexer:
    TWO_CHAR = {"==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "++", "--"}
    SINGLE = set("+-*/%=()[]:,<>")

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
class If: condition: object; body: list; else_body: list
@dataclass
class RepeatUntil: condition: object; body: list
@dataclass
class While: condition: object; body: list
@dataclass
class ForEach: name: str; iterable: object; body: list
@dataclass
class ListOperation: operation: str; value: object; name: str
@dataclass
class Length: value: object
@dataclass
class FunctionDefinition: name: str; parameters: list; body: list
@dataclass
class CallFunction: name: str; arguments: list
@dataclass
class Return: value: object


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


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
            statements.append(self.statement())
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
            if word == "if":
                return self.if_statement()
            if word == "repeat":
                return self.repeat_statement()
            if word == "while":
                return self.while_statement()
            if word == "for":
                return self.for_statement()
            if word == "add":
                return self.list_operation_statement("add")
            if word == "remove":
                return self.list_operation_statement("remove")
            if word == "define":
                return self.function_definition()
            if word == "call":
                return self.function_call()
            if word == "return":
                return self.return_statement()
            if word in ("true", "false"):
                raise SimpleError(f"Line {token.line}: expected a statement, not {word}.")
            # compact assignment/increment, e.g. score++, score += 2
            if self.pos + 1 < len(self.tokens):
                nxt = self.tokens[self.pos + 1]
                if nxt.kind in ("++", "--", "=", "+=", "-=", "*=", "/="):
                    return self.compact_assignment()
        raise SimpleError(f"Line {token.line}: I don't understand this statement.")

    def variable_statement(self):
        style = self.advance().value.lower()
        name = self.expect("WORD", "expected a variable name").value
        if style == "set":
            self.expect("WORD", "expected 'to' after the variable name")
            # Require exact keyword 'to'
            # The previous expect checks token type; validate its value.
            if self.tokens[self.pos - 1].value.lower() != "to":
                raise SimpleError(f"Line {self.current().line}: expected 'to'.")
        else:
            self.expect("=", "expected '=' after the variable name")
        value = self.expression()
        return SetVariable(name, value)

    def create_variable_statement(self):
        self.advance()  # create
        type_token = self.expect("WORD", "expected a type after 'create'")
        declared_type = type_token.value.lower()
        allowed = {"number", "text", "boolean", "list"}
        if declared_type not in allowed:
            raise SimpleError(
                f"Line {type_token.line}: unknown type {declared_type!r}. "
                f"Choose number, text, boolean, or list."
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

    def block(self):
        self.expect("NEWLINE", "expected a new line after ':'")
        self.skip_newlines()
        self.expect("INDENT", "expected an indented block")
        body = []
        self.skip_newlines()
        while not self.check("DEDENT") and not self.check("EOF"):
            body.append(self.statement())
            self.skip_newlines()
        self.expect("DEDENT", "expected the end of the indented block")
        return body

    def function_definition(self):
        self.advance()  # define
        keyword = self.expect("WORD", "expected 'function' after 'define'")
        if keyword.value.lower() != "function":
            raise SimpleError(f"Line {keyword.line}: expected 'function' after 'define'.")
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
        self.expect_end_marker("function")
        return FunctionDefinition(name, parameters, body)

    def function_call(self):
        return self.parse_call()

    def parse_call(self, call_already_consumed=False):
        if not call_already_consumed:
            self.expect("WORD", "expected 'call'")  # call
        name = self.expect("WORD", "expected a function name after 'call'").value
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
                phrase = [x.value.lower() for x in self.tokens[self.pos:self.pos+4]]
                if phrase[:3] == ["greater", "than", "or"] and len(phrase) >= 4 and phrase[3] == "equal":
                    return ">=", 4
                if phrase[:2] == ["greater", "than"]:
                    return ">", 2
            if w == "less" and self.pos + 1 < len(self.tokens):
                phrase = [x.value.lower() for x in self.tokens[self.pos:self.pos+4]]
                if phrase[:3] == ["less", "than", "or"] and len(phrase) >= 4 and phrase[3] == "equal":
                    return "<=", 4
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
        if token.kind == "WORD":
            word = token.value.lower()
            if word == "call":
                return self.parse_call(call_already_consumed=True)
            if word == "true": return Boolean(True)
            if word == "false": return Boolean(False)
            if word == "not": return Unary("not", self.expression(6))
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
            return Variable(token.value)
        if token.kind == "-":
            return Unary("-", self.expression(6))
        raise SimpleError(f"Line {token.line}: expected a value or expression.")


class Interpreter:
    def __init__(self, max_loop_iterations=100_000):
        self.variables = {}
        self.variable_types = {}
        self.functions = {}
        self.function_depth = 0
        self.max_loop_iterations = max_loop_iterations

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
        return False

    def check_declared_type(self, name, value):
        declared_type = self.variable_types.get(name)
        if declared_type and not self.type_matches(value, declared_type):
            actual = (
                "boolean" if isinstance(value, bool) else
                "number" if isinstance(value, (int, float)) else
                "text" if isinstance(value, str) else
                "list" if isinstance(value, list) else type(value).__name__
            )
            raise SimpleError(
                f"Type error: variable {name!r} is {declared_type}, "
                f"but received {actual}."
            )

    def evaluate(self, node):
        if isinstance(node, CallFunction): return self.invoke_function(node)
        if isinstance(node, Number): return node.value
        if isinstance(node, String): return node.value
        if isinstance(node, Boolean): return node.value
        if isinstance(node, Variable):
            if node.name not in self.variables:
                raise SimpleError(f"Unknown variable: {node.name}")
            return self.variables[node.name]
        if isinstance(node, ListLiteral):
            return [self.evaluate(x) for x in node.items]
        if isinstance(node, Length):
            value = self.evaluate(node.value)
            if not isinstance(value, (list, str)):
                raise SimpleError("length expects a list or text value.")
            return len(value)
        if isinstance(node, Unary):
            value = self.evaluate(node.right)
            return not value if node.op == "not" else -value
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
            except (TypeError, KeyError):
                raise SimpleError(f"Invalid operation: {left!r} {node.op} {right!r}")
        raise SimpleError("Internal error: unknown expression.")

    def invoke_function(self, call):
        if call.name not in self.functions:
            raise SimpleError(f"Unknown function: {call.name}")
        definition = self.functions[call.name]
        if len(call.arguments) != len(definition.parameters):
            raise SimpleError(
                f"Function {call.name} expects {len(definition.parameters)} argument(s), "
                f"but received {len(call.arguments)}."
            )
        values = [self.evaluate(argument) for argument in call.arguments]
        previous_variables = self.variables
        previous_types = self.variable_types
        self.variables = dict(previous_variables)
        self.variable_types = dict(previous_types)
        try:
            for parameter, value in zip(definition.parameters, values):
                self.variables[parameter] = value
            self.function_depth += 1
            try:
                self.execute_block(definition.body)
            except ReturnSignal as result:
                return result.value
            finally:
                self.function_depth -= 1
            return None
        finally:
            self.variables = previous_variables
            self.variable_types = previous_types

    def execute_block(self, statements):
        for statement in statements:
            self.execute(statement)

    def execute(self, statement):
        if isinstance(statement, FunctionDefinition):
            if statement.name in self.functions:
                raise SimpleError(f"Function already defined: {statement.name}")
            self.functions[statement.name] = statement
        elif isinstance(statement, CallFunction):
            self.invoke_function(statement)
        elif isinstance(statement, Return):
            if self.function_depth == 0:
                raise SimpleError("'return' can only be used inside a function.")
            raise ReturnSignal(self.evaluate(statement.value) if statement.value is not None else None)
        elif isinstance(statement, CreateVariable):
            if statement.name in self.variables:
                raise SimpleError(f"Variable already exists: {statement.name}")
            value = self.evaluate(statement.value)
            if not self.type_matches(value, statement.declared_type):
                actual = (
                    "boolean" if isinstance(value, bool) else
                    "number" if isinstance(value, (int, float)) else
                    "text" if isinstance(value, str) else
                    "list" if isinstance(value, list) else type(value).__name__
                )
                raise SimpleError(
                    f"Type error: cannot create {statement.declared_type} "
                    f"{statement.name!r} with a {actual} value."
                )
            self.variables[statement.name] = value
            self.variable_types[statement.name] = statement.declared_type
        elif isinstance(statement, SetVariable):
            value = self.evaluate(statement.value)
            self.check_declared_type(statement.name, value)
            self.variables[statement.name] = value
        elif isinstance(statement, ChangeVariable):
            if statement.name not in self.variables:
                raise SimpleError(f"Unknown variable: {statement.name}")
            amount = self.evaluate(statement.value)
            current = self.variables[statement.name]
            if statement.op == "+": updated = current + amount
            elif statement.op == "-": updated = current - amount
            elif statement.op == "*": updated = current * amount
            elif statement.op == "/":
                if amount == 0: raise SimpleError("Cannot divide by zero.")
                updated = current / amount
            else:
                raise SimpleError(f"Unknown assignment operator: {statement.op}")
            self.check_declared_type(statement.name, updated)
            self.variables[statement.name] = updated
        elif isinstance(statement, Show):
            print(self.evaluate(statement.value))
        elif isinstance(statement, If):
            if self.evaluate(statement.condition):
                self.execute_block(statement.body)
            else:
                self.execute_block(statement.else_body)
        elif isinstance(statement, ListOperation):
            if statement.name not in self.variables:
                raise SimpleError(f"Unknown list: {statement.name}")
            target = self.variables[statement.name]
            if not isinstance(target, list):
                raise SimpleError(f"Variable {statement.name!r} is not a list.")
            value = self.evaluate(statement.value)
            if statement.operation == "add":
                target.append(value)
            else:
                try:
                    target.remove(value)
                except ValueError:
                    raise SimpleError(f"Cannot remove {value!r}: it is not in {statement.name}.")
        elif isinstance(statement, While):
            count = 0
            while self.evaluate(statement.condition):
                if count >= self.max_loop_iterations:
                    raise SimpleError("Loop safety limit reached (100,000 iterations).")
                self.execute_block(statement.body)
                count += 1
        elif isinstance(statement, ForEach):
            values = self.evaluate(statement.iterable)
            if not isinstance(values, (list, str)):
                raise SimpleError("A for-each loop needs a list or text value.")
            # The loop variable exists only inside this loop.
            had_value = statement.name in self.variables
            old_value = self.variables.get(statement.name)
            had_type = statement.name in self.variable_types
            old_type = self.variable_types.get(statement.name)
            try:
                for index, value in enumerate(list(values)):
                    if index >= self.max_loop_iterations:
                        raise SimpleError("Loop safety limit reached (100,000 iterations).")
                    self.variables[statement.name] = value
                    self.variable_types.pop(statement.name, None)
                    self.execute_block(statement.body)
            finally:
                if had_value:
                    self.variables[statement.name] = old_value
                else:
                    self.variables.pop(statement.name, None)
                if had_type:
                    self.variable_types[statement.name] = old_type
                else:
                    self.variable_types.pop(statement.name, None)
        elif isinstance(statement, RepeatUntil):
            count = 0
            while not self.evaluate(statement.condition):
                if count >= self.max_loop_iterations:
                    raise SimpleError("Loop safety limit reached (100,000 iterations).")
                self.execute_block(statement.body)
                count += 1


def run(source):
    tokens = Lexer().tokenize(source)
    tree = Parser(tokens).parse()
    Interpreter().execute_block(tree)


def main():
    if len(sys.argv) != 2:
        print("Usage: python simple.py your_program.simple")
        raise SystemExit(2)
    filename = sys.argv[1]
    try:
        with open(filename, "r", encoding="utf-8") as file:
            run(file.read())
    except (OSError, SimpleError) as error:
        print(f"SIMPLE error: {error}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
