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
            self.run_compiled(source)

    def test_logical_short_circuit(self):
        output, _ = self.run_compiled("show false and missing_value\n")
        self.assertEqual(output, "False\n")

    def test_native_for_each_list_and_string(self):
        source = '\n'.join([
            'for each item in ["A", "B"]:', '    show item', 'end for',
            'for letter in "xy":', '    show letter', 'end for', ''
        ])
        output, instructions = self.run_compiled(source)
        self.assertEqual(output, 'A\nB\nx\ny\n')
        opcodes = [item["opcode"] for item in instructions]
        self.assertIn("ITER_START", opcodes)
        self.assertIn("ITER_NEXT", opcodes)
        self.assertNotIn("EXECUTE_AST", opcodes)

    def test_for_each_restores_existing_variable(self):
        source = '\n'.join([
            'set item to "outside"', 'for each item in [1, 2]:',
            '    show item', 'end for', 'show item', ''
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, '1\n2\noutside\n')

    def test_break_exits_for_each_and_restores_variable(self):
        source = '\n'.join([
            'set item to 99', 'for each item in [1, 2, 3]:',
            '    if item == 2:', '        break', '    end if',
            '    show item', 'end for', 'show item', ''
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, '1\n99\n')

    def test_continue_skips_for_each_iteration(self):
        source = '\n'.join([
            'for each item in [1, 2, 3, 4]:',
            '    if item == 2:', '        continue', '    end if',
            '    show item', 'end for', ''
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, '1\n3\n4\n')

    def test_nested_for_each_loops(self):
        source = '\n'.join([
            'for each outer in [1, 2]:',
            '    for each inner in ["a", "b"]:',
            '        show outer', '        show inner',
            '    end for', 'end for', ''
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, '1\na\n1\nb\n2\na\n2\nb\n')

    def test_break_and_continue_in_while(self):
        source = '\n'.join([
            'set n to 0', 'while n < 10:', '    increase n by 1',
            '    if n == 2:', '        continue', '    end if',
            '    if n == 5:', '        break', '    end if',
            '    show n', 'end while', ''
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, '1\n3\n4\n')

    def test_loop_variable_restored_after_nested_break(self):
        source = '\n'.join([
            'set item to 50', 'for each item in [1, 2]:',
            '    for each inner in [8, 9]:', '        break', '    end for',
            '    show item', 'end for', 'show item', ''
        ])
        output, _ = self.run_compiled(source)
        self.assertEqual(output, '1\n2\n50\n')

    def test_break_outside_loop_has_source_line(self):
        with self.assertRaisesRegex(simple.SimpleError, "Line 2: 'break' can only be used inside a loop"):
            simple.Compiler().compile_source('show "hello"\nbreak\n')

    def test_runtime_error_has_source_line(self):
        with self.assertRaisesRegex(simple.SimpleError, "Line 3: Unknown variable: missing"):
            self.run_compiled('show 1\nshow 2\nshow missing\n')

    def test_return_inside_native_for_each_restores_vm_state(self):
        source = "\n".join([
            "define function first(items):",
            "    for each item in items:",
            "        return item",
            "    end for",
            "    return 0",
            "end function",
            "show call first([4, 5])",
            "show 99",
            ""
        ])
        output, instructions = self.run_compiled(source)
        self.assertEqual(output, "4\n99\n")
        self.assertIn("ITER_START", [item["opcode"] for item in instructions])

    def test_direct_interpreter_loop_control(self):
        source = '\n'.join([
            'for each n in [1, 2, 3]:',
            '    if n == 2:', '        continue', '    end if',
            '    show n', 'end for', ''
        ])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            simple.run(source)
        self.assertEqual(output.getvalue(), '1\n3\n')


if __name__ == "__main__":
    unittest.main()
