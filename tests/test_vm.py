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

    def test_advanced_ast_compatibility(self):
        source = "\n".join([
            "define function double(number):", "    return number * 2", "end function",
            "show call double(21)", 'for each name in ["Ali", "Sara"]:', "    show name",
            "end for", "try:", "    show missing_value", "except problem:",
            '    show "caught"', "end try", ""
        ])
        output, instructions = self.run_compiled(source)
        self.assertEqual(output, "42\nAli\nSara\ncaught\n")
        self.assertIn("EXECUTE_AST", [item["opcode"] for item in instructions])

    def test_logical_short_circuit(self):
        output, _ = self.run_compiled("show false and missing_value\n")
        self.assertEqual(output, "False\n")


if __name__ == "__main__":
    unittest.main()
