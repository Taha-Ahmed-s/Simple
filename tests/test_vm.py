import contextlib
import io
import tempfile
import unittest
from pathlib import Path
import simple


class StackVMTests(unittest.TestCase):
    def run_compiled(self, source):
        with tempfile.TemporaryDirectory() as folder:
            source_path = Path(folder) / "test.simple"
            bytecode_path = Path(folder) / "test.sbc"
            source_path.write_text(source, encoding="utf-8")
            simple.Compiler().compile_file(source_path, bytecode_path)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                simple.run_bytecode(bytecode_path)
            return output.getvalue(), simple.load_bytecode(bytecode_path)

    def test_arithmetic_uses_stack_instructions(self):
        output, instructions = self.run_compiled("set x to 10\nset y to 20\nshow x + y\n")
        self.assertEqual(output, "30\n")
        opcodes = [item["opcode"] for item in instructions]
        self.assertIn("PUSH_CONST", opcodes)
        self.assertIn("BINARY", opcodes)
        self.assertNotIn("EXECUTE_AST", opcodes)

    def test_if_and_while(self):
        source = "\n".join([
            "set n to 0", "while n < 3:", "    show n",
            "    increase n by 1", "end while", "if n == 3:",
            '    show "yes"', "else:", '    show "no"', "end if", ""
        ])
        output, instructions = self.run_compiled(source)
        self.assertEqual(output, "0\n1\n2\nyes\n")
        opcodes = [item["opcode"] for item in instructions]
        self.assertIn("JUMP", opcodes)
        self.assertIn("JUMP_IF_FALSE", opcodes)

    def test_lists_and_dictionaries(self):
        source = 'set nums to [2, 4, 6]\nshow length of nums\ncreate dictionary student = {"name": "Ali"}\nshow student["name"]\n'
        output, _ = self.run_compiled(source)
        self.assertEqual(output, "3\nAli\n")

    def test_functions_are_native_and_recursive(self):
        source = "\n".join([
            "define function double(n):", "    return n * 2", "end function",
            "define function factorial(n):", "    if n <= 1:", "        return 1",
            "    else:", "        return n * call factorial(n - 1)", "    end if", "end function",
            "show call double(21)", "show call factorial(5)", "call double(3)", ""
        ])
        output, instructions = self.run_compiled(source)
        self.assertEqual(output, "42\n120\n")
        opcodes = [item["opcode"] for item in instructions]
        self.assertIn("DEFINE_FUNCTION", opcodes)
        self.assertIn("CALL", opcodes)
        self.assertIn("RETURN", opcodes)
        self.assertNotIn("EXECUTE_AST", opcodes)

    def test_function_scope_is_restored(self):
        source = "\n".join([
            "set outside to 100", "define function change(value):",
            "    set outside to value", "    return outside", "end function",
            "show call change(7)", "show outside", ""
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, "7\n100\n")

    def test_return_from_compatibility_loop_inside_function(self):
        source = "\n".join([
            "define function first(items):", "    for each item in items:",
            "        return item", "    end for", "    return 0", "end function",
            "show call first([4, 5])", ""
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, "4\n")

    def test_function_argument_count_error(self):
        source = "define function one(x):\n    return x\nend function\nshow call one()\n"
        with self.assertRaisesRegex(simple.SimpleError, "expects 1 argument"):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "bad.simple"
                bytecode = Path(folder) / "bad.sbc"
                path.write_text(source, encoding="utf-8")
                simple.Compiler().compile_file(path, bytecode)
                simple.run_bytecode(bytecode)

    def test_advanced_ast_compatibility(self):
        source = "\n".join([
            'for each name in ["Ali", "Sara"]:', "    show name", "end for",
            "try:", "    show missing_value", "except problem:",
            '    show "caught"', "end try", ""
        ])
        output, instructions = self.run_compiled(source)
        self.assertEqual(output, "Ali\nSara\ncaught\n")
        self.assertIn("EXECUTE_AST", [item["opcode"] for item in instructions])

    def test_logical_short_circuit(self):
        output, _ = self.run_compiled("show false and missing_value\n")
        self.assertEqual(output, "False\n")


if __name__ == "__main__":
    unittest.main()
