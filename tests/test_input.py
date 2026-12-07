import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("simple_input_v17", ROOT / "simple.py")
simple = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(simple)


class InputFeatureTests(unittest.TestCase):
    def test_parser_builds_user_input_node(self):
        node = simple.Parser(simple.Lexer().tokenize(
            'ask user for name with "Name: "\n'
        )).parse()[0]
        self.assertIsInstance(node, simple.Input)
        self.assertEqual((node.name, node.kind), ("name", "user"))

    def test_parser_builds_number_input_node(self):
        node = simple.Parser(simple.Lexer().tokenize(
            'ask number for age with "Age: "\n'
        )).parse()[0]
        self.assertIsInstance(node, simple.Input)
        self.assertEqual((node.name, node.kind), ("age", "number"))

    def test_parser_builds_bounded_input_node(self):
        node = simple.Parser(simple.Lexer().tokenize(
            'ask number for age between 1 and 120 with "Age: "\n'
        )).parse()[0]
        self.assertEqual(node.minimum.value, 1)
        self.assertEqual(node.maximum.value, 120)

    def test_interpreter_user_input(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="Ada"):
            with contextlib.redirect_stdout(output):
                simple.run('ask user for name with "Name: "\nshow name\n')
        self.assertEqual(output.getvalue(), "Ada\n")

    def test_interpreter_number_input_and_integer_preservation(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="42"):
            with contextlib.redirect_stdout(output):
                simple.run('ask number for age with "Age: "\nshow age\n')
        self.assertEqual(output.getvalue(), "42\n")

    def test_invalid_number_retries_until_valid(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["twenty", "20"]):
            with contextlib.redirect_stdout(output):
                simple.run('ask number for age with "Age: "\nshow age\n')
        self.assertIn("Invalid number", output.getvalue())
        self.assertTrue(output.getvalue().endswith("20\n"))

    def test_bounded_number_retries_out_of_range_values(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["0", "121", "30"]):
            with contextlib.redirect_stdout(output):
                simple.run('ask number for age between 1 and 120 with "Age: "\nshow age\n')
        self.assertIn("at least 1", output.getvalue())
        self.assertIn("at most 120", output.getvalue())
        self.assertTrue(output.getvalue().endswith("30\n"))

    def test_compiled_vm_uses_native_bounded_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.simple"
            path.write_text(
                'ask number for age between 1 and 120 with "Age: "\nshow age\n',
                encoding="utf-8",
            )
            bytecode_path = simple.Compiler().compile_file(path)
            import json
            program = json.loads(Path(bytecode_path).read_text(encoding="utf-8"))
            input_instruction = next(i for i in program["instructions"] if i["opcode"] == "INPUT")
            self.assertEqual(input_instruction["operand"], {
                "name": "age", "kind": "number", "bounded": True, "required": False
            })
            output = io.StringIO()
            with patch("builtins.input", side_effect=["bad", "121", "45"]):
                with contextlib.redirect_stdout(output):
                    simple.run_bytecode(bytecode_path)
            self.assertIn("Invalid number", output.getvalue())
            self.assertIn("at most 120", output.getvalue())
            self.assertTrue(output.getvalue().endswith("45\n"))

    def test_bytecode_validator_rejects_bad_input_operand(self):
        import json
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.sbc"
            path.write_text(json.dumps({
                "format": "SIMPLE_BYTECODE", "version": simple.BYTECODE_VERSION, "vm": "SIMPLE_STACK_VM",
                "instructions": [{"opcode": "INPUT", "operand": {
                    "name": "age", "kind": "number", "bounded": "yes"
                }}],
            }), encoding="utf-8")
            with self.assertRaises(simple.SimpleError) as caught:
                simple.load_bytecode(path)
            self.assertIn("bad INPUT operand", str(caught.exception))


    def test_bounded_input_accepts_both_inclusive_boundaries(self):
        for entered in ("1", "120"):
            output = io.StringIO()
            with patch("builtins.input", return_value=entered):
                with contextlib.redirect_stdout(output):
                    simple.run('ask number for age between 1 and 120 with "Age: "\nshow age\n')
            self.assertTrue(output.getvalue().endswith(f"{entered}\n"))

    def test_bounded_input_rejects_reversed_range(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="5"):
            with contextlib.redirect_stdout(output):
                with self.assertRaises(simple.SimpleError) as caught:
                    simple.run('ask number for age between 10 and 1 with "Age: "\n')
        self.assertIn("cannot be greater", str(caught.exception))

    def test_bounded_input_rejects_non_numeric_limit(self):
        with patch("builtins.input", return_value="5"):
            with self.assertRaises(simple.SimpleError) as caught:
                simple.run('let low = "one"\nask number for age between low and 10 with "Age: "\n')
        self.assertIn("minimum input limit", str(caught.exception))

    def test_bounded_input_compiled_vm_accepts_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "boundary.simple"
            path.write_text(
                'ask number for age between 1 and 120 with "Age: "\nshow age\n',
                encoding="utf-8",
            )
            bytecode_path = simple.Compiler().compile_file(path)
            output = io.StringIO()
            with patch("builtins.input", return_value="120"):
                with contextlib.redirect_stdout(output):
                    simple.run_bytecode(bytecode_path)
            self.assertTrue(output.getvalue().endswith("120\n"))


    def test_parser_builds_required_user_input_node(self):
        node = simple.Parser(simple.Lexer().tokenize(
            'ask user for name required with "Name: "\n'
        )).parse()[0]
        self.assertIsInstance(node, simple.Input)
        self.assertTrue(node.required)

    def test_required_text_retries_empty_and_whitespace(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["", "   ", "Ada"]):
            with contextlib.redirect_stdout(output):
                simple.run('ask user for name required with "Name: "\nshow name\n')
        self.assertEqual(output.getvalue().count("is required"), 2)
        self.assertTrue(output.getvalue().endswith("Ada\n"))

    def test_required_text_compiled_vm_retries_blank(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "required.simple"
            path.write_text(
                'ask user for name required with "Name: "\nshow name\n',
                encoding="utf-8",
            )
            bytecode_path = simple.Compiler().compile_file(path)
            import json
            program = json.loads(Path(bytecode_path).read_text(encoding="utf-8"))
            operand = next(i["operand"] for i in program["instructions"] if i["opcode"] == "INPUT")
            self.assertEqual(operand, {
                "name": "name", "kind": "user", "bounded": False, "required": True
            })
            output = io.StringIO()
            with patch("builtins.input", side_effect=["  ", "Grace"]):
                with contextlib.redirect_stdout(output):
                    simple.run_bytecode(bytecode_path)
            self.assertIn("is required", output.getvalue())
            self.assertTrue(output.getvalue().endswith("Grace\n"))

    def test_optional_text_input_still_accepts_empty_answer(self):
        output = io.StringIO()
        with patch("builtins.input", return_value=""):
            with contextlib.redirect_stdout(output):
                simple.run('ask user for nickname with "Nickname: "\nshow nickname\n')
        self.assertEqual(output.getvalue(), "\n")

    def test_required_text_preserves_entered_whitespace(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="  Ada  "):
            with contextlib.redirect_stdout(output):
                simple.run('ask user for name required with "Name: "\nshow name\n')
        self.assertEqual(output.getvalue(), "  Ada  \n")

    def test_required_rejected_for_numeric_input(self):
        with self.assertRaises(simple.SimpleError) as caught:
            simple.Parser(simple.Lexer().tokenize(
                'ask number for age required with "Age: "\n'
            )).parse()
        self.assertIn("only be used with user", str(caught.exception))

    def test_bytecode_validator_rejects_required_number_input(self):
        import json
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad_required.sbc"
            path.write_text(json.dumps({
                "format": "SIMPLE_BYTECODE", "version": simple.BYTECODE_VERSION, "vm": "SIMPLE_STACK_VM",
                "instructions": [{"opcode": "INPUT", "operand": {
                    "name": "age", "kind": "number", "required": True
                }}],
            }), encoding="utf-8")
            with self.assertRaises(simple.SimpleError) as caught:
                simple.load_bytecode(path)
            self.assertIn("bad INPUT operand", str(caught.exception))

    def test_parser_builds_choice_input_node(self):
        node = simple.Parser(simple.Lexer().tokenize(
            'ask choice for payment from ["Cash", "Card"] with "Payment: "\n'
        )).parse()[0]
        self.assertIsInstance(node, simple.Input)
        self.assertEqual(node.kind, "choice")
        self.assertEqual([item.value for item in node.choices.items], ["Cash", "Card"])

    def test_choice_input_displays_menu_and_returns_selected_text(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="2"):
            with contextlib.redirect_stdout(output):
                simple.run('ask choice for payment from ["Cash", "Card", "Bank Transfer"] with "Choose: "\nshow payment\n')
        self.assertIn("1. Cash", output.getvalue())
        self.assertIn("2. Card", output.getvalue())
        self.assertIn("3. Bank Transfer", output.getvalue())
        self.assertTrue(output.getvalue().endswith("Card\n"))

    def test_choice_input_retries_invalid_text_and_out_of_range_number(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["Card", "0", "4", "3"]):
            with contextlib.redirect_stdout(output):
                simple.run('ask choice for payment from ["Cash", "Card", "Bank Transfer"] with "Choose: "\nshow payment\n')
        self.assertEqual(output.getvalue().count("Invalid choice"), 3)
        self.assertTrue(output.getvalue().endswith("Bank Transfer\n"))
        self.assertGreaterEqual(output.getvalue().count("1. Cash"), 4)

    def test_compiled_vm_supports_choice_input_and_retries(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "choice.simple"
            path.write_text(
                'ask choice for payment from ["Cash", "Card"] with "Choose: "\nshow payment\n',
                encoding="utf-8",
            )
            bytecode_path = simple.Compiler().compile_file(path)
            import json
            program = json.loads(Path(bytecode_path).read_text(encoding="utf-8"))
            operand = next(i["operand"] for i in program["instructions"] if i["opcode"] == "INPUT")
            self.assertEqual(operand, {
                "name": "payment", "kind": "choice", "bounded": False,
                "required": False, "choice": True,
            })
            output = io.StringIO()
            with patch("builtins.input", side_effect=["9", "2"]):
                with contextlib.redirect_stdout(output):
                    simple.run_bytecode(bytecode_path)
            self.assertIn("Invalid choice", output.getvalue())
            self.assertTrue(output.getvalue().endswith("Card\n"))

    def test_choice_input_rejects_empty_options(self):
        with patch("builtins.input", return_value="1"):
            with self.assertRaises(simple.SimpleError) as caught:
                simple.run('ask choice for payment from [] with "Choose: "\n')
        self.assertIn("non-empty list", str(caught.exception))

    def test_choice_input_rejects_non_text_options(self):
        with patch("builtins.input", return_value="1"):
            with self.assertRaises(simple.SimpleError) as caught:
                simple.run('ask choice for payment from ["Cash", 2] with "Choose: "\n')
        self.assertIn("non-empty text", str(caught.exception))

    def test_bytecode_validator_rejects_choice_flag_mismatch(self):
        import json
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad_choice.sbc"
            path.write_text(json.dumps({
                "format": "SIMPLE_BYTECODE", "version": simple.BYTECODE_VERSION, "vm": "SIMPLE_STACK_VM",
                "instructions": [{"opcode": "INPUT", "operand": {
                    "name": "payment", "kind": "user", "choice": True
                }}],
            }), encoding="utf-8")
            with self.assertRaises(simple.SimpleError) as caught:
                simple.load_bytecode(path)
            self.assertIn("bad INPUT operand", str(caught.exception))


    def test_validation_function_retries_until_true(self):
        source = '''define validation valid_age(value):
    return value >= 18 and value <= 120
end validation
ask number for age using valid_age with "Age: " otherwise show "Age must be 18-120."
show age
'''
        output = io.StringIO()
        with patch("builtins.input", side_effect=["12", "25"]):
            with contextlib.redirect_stdout(output):
                simple.run(source)
        self.assertIn("Age must be 18-120.", output.getvalue())
        self.assertTrue(output.getvalue().endswith("25\n"))

    def test_validation_function_compiled_vm_retries(self):
        source = '''define validation valid_name(value):
    return length(value) >= 3
end validation
ask user for username using valid_name with "Name: " otherwise show "At least three characters."
show username
'''
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "validated.simple"
            path.write_text(source, encoding="utf-8")
            bytecode = simple.Compiler().compile_file(path)
            output = io.StringIO()
            with patch("builtins.input", side_effect=["Al", "Ada"]):
                with contextlib.redirect_stdout(output):
                    simple.run_bytecode(bytecode)
        self.assertIn("At least three characters.", output.getvalue())
        self.assertTrue(output.getvalue().endswith("Ada\n"))

    def test_validation_function_must_return_boolean(self):
        source = '''define validation bad(value):
    return 1
end validation
ask user for name using bad with "Name: "
'''
        with patch("builtins.input", return_value="Ada"):
            with self.assertRaisesRegex(simple.SimpleError, "must return true or false"):
                simple.run(source)

    def test_parser_rejects_validation_with_wrong_parameter_count(self):
        source = '''define validation bad(a, b):
    return true
end validation
'''
        with self.assertRaisesRegex(simple.SimpleError, "exactly one parameter"):
            simple.Parser(simple.Lexer().tokenize(source)).parse()

    def test_choice_input_supports_reusable_validation(self):
        source = '''define validation is_card(value):
    return value == "Card"
end validation
ask choice for payment using is_card from ["Cash", "Card"] with "Payment: " otherwise show "Card only."
show payment
'''
        output = io.StringIO()
        with patch("builtins.input", side_effect=["1", "2"]):
            with contextlib.redirect_stdout(output):
                simple.run(source)
        self.assertIn("Card only.", output.getvalue())
        self.assertTrue(output.getvalue().endswith("Card\n"))

    def test_regular_function_cannot_be_used_as_validator(self):
        source = '''define function always_ok(value):
    return true
end function
ask user for name using always_ok with "Name: "
'''
        with patch("builtins.input", return_value="Ada"):
            with self.assertRaisesRegex(simple.SimpleError, "not a defined validation function"):
                simple.run(source)
