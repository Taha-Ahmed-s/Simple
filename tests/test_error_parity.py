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


    def test_unknown_function_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            "call missing_function()\n"
        )
        self.assertIn("Unknown function: missing_function", message)

    def test_function_argument_count_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            "define function greet(name):\n"
            '    show "Hello " + name\n'
            "end function\n"
            "call greet()\n"
        )
        self.assertIn("greet", message)

    def test_empty_list_error_parity(self):
        message = self.assert_interpreter_vm_error_match(
            "let xs = []\nshow xs[0]\n"
        )
        self.assertTrue(message)

    def test_empty_dictionary_error_parity(self):
        message = self.assert_interpreter_vm_error_match(
            'let data = {}\nshow data["missing"]\n'
        )
        self.assertTrue(message)

    def test_invalid_list_index_error_parity(self):
        message = self.assert_interpreter_vm_error_match(
            "let xs = [10, 20]\nshow xs[5]\n"
        )
        self.assertTrue(message)

    def test_missing_dictionary_key_error_parity(self):
        message = self.assert_interpreter_vm_error_match(
            'let data = {"name": "Ali"}\nshow data["age"]\n'
        )
        self.assertTrue(message)

    def test_imported_function_type_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            'import "helpers.simple" as helpers\n'
            "call helpers.fail()\n",
            {
                "helpers.simple": (
                    "define function fail():\n"
                    '    set result to "hello" - 5\n'
                    "end function\n"
                )
            },
        )
        self.assertIn("Type error:", message)
        self.assertIn("helpers.simple:", message)

    def test_nested_function_scope_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            "define function outer():\n"
            "    define function inner():\n"
            "        show missing_value\n"
            "    end function\n"
            "    call inner()\n"
            "end function\n"
            "call outer()\n"
        )
        self.assertIn("Unknown variable: missing_value", message)
        self.assertIn("program.simple:", message)

    def test_nested_missing_module_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            'import "outer.simple" as outer\n'
            "show outer.value\n",
            {
                "outer.simple": (
                    'import "missing.simple" as missing\n'
                    "set value to 42\n"
                )
            },
        )
        self.assertIn("Module not found", message)

    def test_imported_module_load_error_matches(self):
        message = self.assert_interpreter_vm_error_match(
            'import "broken.simple" as broken\n'
            "show broken.value\n",
            {
                "broken.simple": (
                    'set value to "hello" - 5\n'
                )
            },
        )
        self.assertIn("Type error:", message)
        self.assertIn("broken.simple:", message)

    def assert_interpreter_vm_output_match(self, source):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "program.simple"
            source_path.write_text(source, encoding="utf-8")

            interpreter_output = io.StringIO()
            with contextlib.redirect_stdout(interpreter_output):
                simple.run(source, filename=source_path)

            bytecode_path = simple.Compiler().compile_file(source_path)
            vm_output = io.StringIO()
            with contextlib.redirect_stdout(vm_output):
                simple.run_bytecode(bytecode_path)

            self.assertEqual(interpreter_output.getvalue(), vm_output.getvalue())
            return interpreter_output.getvalue()

    def test_nested_function_variable_isolation(self):
        output = self.assert_interpreter_vm_output_match(
            "let value = 100\n"
            "define function outer():\n"
            "    let value = 20\n"
            "    define function inner():\n"
            "        let value = 5\n"
            "        return value\n"
            "    end function\n"
            "    show call inner()\n"
            "    return value\n"
            "end function\n"
            "show call outer()\n"
            "show value\n"
        )
        self.assertEqual(output, "5\n20\n100\n")

    def test_function_local_variable_does_not_leak(self):
        message = self.assert_interpreter_vm_error_match(
            "define function create_value():\n"
            "    let secret = 42\n"
            "    return secret\n"
            "end function\n"
            "show call create_value()\n"
            "show secret\n"
        )
        self.assertIn("Unknown variable: secret", message)

    def test_nested_function_calls_output_parity(self):
        output = self.assert_interpreter_vm_output_match(
            "define function double(value):\n"
            "    return value * 2\n"
            "end function\n"
            "define function calculate(value):\n"
            "    return call double(call double(value))\n"
            "end function\n"
            "show call calculate(5)\n"
        )
        self.assertEqual(output, "20\n")

    def test_function_return_value_as_argument_parity(self):
        output = self.assert_interpreter_vm_output_match(
            "define function add(left, right):\n"
            "    return left + right\n"
            "end function\n"
            "define function get_value():\n"
            "    return 10\n"
            "end function\n"
            "show call add(call get_value(), 5)\n"
        )
        self.assertEqual(output, "15\n")


    def test_mutual_recursion_output_parity(self):
        output = self.assert_interpreter_vm_output_match(
            "define function is_even(n):\n"
            "    if n == 0:\n"
            "        return true\n"
            "    end if\n"
            "    return call is_odd(n - 1)\n"
            "end function\n"
            "define function is_odd(n):\n"
            "    if n == 0:\n"
            "        return false\n"
            "    end if\n"
            "    return call is_even(n - 1)\n"
            "end function\n"
            "show call is_even(10)\n"
            "show call is_odd(10)\n"
        )
        self.assertEqual(output, "True\nFalse\n")




    def test_dictionary_index_update_output_parity(self):
        output = self.assert_interpreter_vm_output_match(
            'let data = {"name": "Ali", "score": 80}\n'
            'show data["name"]\n'
            'set data["score"] to 95\n'
            'show data["score"]\n'
        )
        self.assertEqual(output, "Ali\n95\n")

    def test_collection_builtins_output_parity(self):
        output = self.assert_interpreter_vm_output_match(
            "let xs = [4, 8, 12]\n"
            "let data = {\"a\": 1, \"b\": 2}\n"
            "show contains(xs, 8)\n"
            "show index_of(xs, 12)\n"
            "show keys(data)\n"
            "show values(data)\n"
        )
        self.assertEqual(
            output,
            "True\n2\n['a', 'b']\n[1, 2]\n"
        )

    def test_list_index_read_output_parity(self):
        output = self.assert_interpreter_vm_output_match(
            "let xs = [10, 20, 30]\n"
            "show xs[1]\n"
            "show xs\n"
        )
        self.assertEqual(output, "20\n[10, 20, 30]\n")



  

if __name__ == "__main__":
    unittest.main()
