import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import simple


class RuntimeErrorParityTests(unittest.TestCase):
    def assert_interpreter_vm_error_match(self, source, extra_files=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "program.simple"
            source_path.write_text(source, encoding="utf-8")
            for relative_name, content in (extra_files or {}).items():
                path = root / relative_name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")

            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(simple.SimpleError) as interpreter_result:
                    simple.run(source, filename=source_path)

            bytecode_path = simple.Compiler().compile_file(source_path)
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(simple.SimpleError) as vm_result:
                    simple.run_bytecode(bytecode_path)

            self.assertEqual(str(interpreter_result.exception), str(vm_result.exception))
            return str(interpreter_result.exception)

    def test_unknown_variable_error_matches(self):
        message = self.assert_interpreter_vm_error_match("show missing_name\n")
        self.assertIn("program.simple:1: Unknown variable: missing_name", message)

    def test_type_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            'set result to "hello" - 3\n'
        )
        self.assertIn("Type error: cannot use '-' with text and number.", message)

    def test_divide_by_zero_error_matches(self):
        message = self.assert_interpreter_vm_error_match("set result to 10 / 0\n")
        self.assertIn("Cannot divide by zero.", message)

    def test_method_argument_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            "set items to [1, 2]\nshow items.append(1, 2)\n"
        )
        self.assertIn("program.simple:2: Method append()", message)

    def test_nested_function_error_matches_without_duplicate_location(self):
        message = self.assert_interpreter_vm_error_match(
            "define function fail():\n"
            "    show missing_name\n"
            "end function\n"
            "call fail()\n"
        )
        self.assertIn("program.simple:2: Unknown variable: missing_name", message)
        self.assertEqual(message.count("program.simple:"), 1)

    def test_imported_function_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            'import "helpers.simple" as helpers\ncall helpers.fail()\n',
            {
                "helpers.simple": (
                    "define function fail():\n"
                    "    show missing_name\n"
                    "end function\n"
                )
            },
        )
        self.assertIn("helpers.simple:2: Unknown variable: missing_name", message)
        self.assertNotIn("program.simple:", message)


if __name__ == "__main__":
    unittest.main()
