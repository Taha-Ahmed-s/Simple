import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import simple


class InputFeatureTests(unittest.TestCase):
    def test_parser_builds_user_input_node(self):
        tree = simple.Parser(simple.Lexer().tokenize(
            'ask user for name with "Name: "\n'
        )).parse()
        self.assertIsInstance(tree[0], simple.Input)
        self.assertEqual((tree[0].name, tree[0].kind), ("name", "user"))

    def test_parser_builds_number_input_node(self):
        tree = simple.Parser(simple.Lexer().tokenize(
            'ask number for age with "Age: "\n'
        )).parse()
        self.assertEqual((tree[0].name, tree[0].kind), ("age", "number"))

    def test_interpreter_user_input(self):
        with patch("builtins.input", return_value="Sara"):
            interpreter = simple.Interpreter()
            interpreter.execute_block(simple.Parser(simple.Lexer().tokenize(
                'ask user for name with "Name: "\n'
            )).parse())
        self.assertEqual(interpreter.variables["name"], "Sara")

    def test_interpreter_number_input_and_integer_preservation(self):
        with patch("builtins.input", return_value="21"):
            interpreter = simple.Interpreter()
            interpreter.execute_block(simple.Parser(simple.Lexer().tokenize(
                'ask number for age with "Age: "\n'
            )).parse())
        self.assertEqual(interpreter.variables["age"], 21)
        self.assertIs(type(interpreter.variables["age"]), int)

    def test_invalid_number_has_clear_error(self):
        with patch("builtins.input", return_value="twenty"):
            interpreter = simple.Interpreter()
            tree = simple.Parser(simple.Lexer().tokenize(
                'ask number for age with "Age: "\n'
            )).parse()
            with self.assertRaisesRegex(simple.SimpleError, "Please enter a number"):
                interpreter.execute_block(tree)

    def test_compiled_vm_uses_native_input_opcode(self):
        source = 'ask number for count with "Count: "\nshow count\n'
        program = simple.Compiler().compile_source(source)
        self.assertIn("INPUT", [item["opcode"] for item in program["instructions"]])
        output = io.StringIO()
        with patch("builtins.input", return_value="7"), contextlib.redirect_stdout(output):
            vm = simple.StackVirtualMachine()
            vm.run(program["instructions"])
        self.assertEqual(vm.interpreter.variables["count"], 7)
        self.assertEqual(output.getvalue(), "7\n")

    def test_bytecode_validator_rejects_bad_input_operand(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.sbc"
            path.write_text(json.dumps({
                "format": simple.BYTECODE_FORMAT,
                "version": simple.BYTECODE_VERSION,
                "vm": "SIMPLE_STACK_VM",
                "instructions": [
                    {"opcode": "INPUT", "operand": {"name": "age", "kind": "boolean"}},
                    {"opcode": "HALT"},
                ],
            }))
            with self.assertRaisesRegex(simple.SimpleError, "bad INPUT operand"):
                simple.load_bytecode(path)


if __name__ == "__main__":
    unittest.main()
