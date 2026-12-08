import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("simple_under_test", ROOT / "simple.py")
simple = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(simple)


class SimpleV15Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def run_source(self, source, filename=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            simple.run(source, filename=filename)
        return output.getvalue()

    def run_compiled(self, source, filename):
        filename = Path(filename)
        filename.write_text(source, encoding="utf-8")
        bytecode = simple.Compiler().compile_file(filename)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            simple.run_bytecode(bytecode)
        return output.getvalue()

    def test_arithmetic(self):
        self.assertEqual(self.run_source("show 10 + 20\n"), "30\n")

    def test_variable_assignment(self):
        self.assertEqual(self.run_source("let answer = 42\nshow answer\n"), "42\n")

    def test_if_else(self):
        source = "if true:\n    show 1\nelse:\n    show 2\nend if\n"
        self.assertEqual(self.run_source(source), "1\n")

    def test_while_loop(self):
        source = "let n = 0\nwhile n < 3:\n    show n\n    n += 1\nend while\n"
        self.assertEqual(self.run_source(source), "0\n1\n2\n")

    def test_for_each_loop(self):
        source = "for each n in [1, 2, 3]:\n    show n\nend for\n"
        self.assertEqual(self.run_source(source), "1\n2\n3\n")

    def test_continue_and_break(self):
        source = """for each n in [1, 2, 3, 4]:
    if n == 2:
        continue
    end if
    if n == 4:
        break
    end if
    show n
end for
"""
        self.assertEqual(self.run_source(source), "1\n3\n")
    def test_interpreter_vm_parity_string_concatenation(self):
        source = '''let first = "Hello"
let second = "World"
show first + " " + second
'''
        self.assertEqual(
            self.assert_execution_parity(source),
            "Hello World\n"
        )

    def test_interpreter_vm_parity_string_length(self):
        source = '''show length("SIMPLE")
show length("")
show length("Hello World")
'''
        self.assertEqual(
            self.assert_execution_parity(source),
            "6\n0\n11\n"
        )

    def test_interpreter_vm_parity_string_contains(self):
        source = '''show contains("Hello World", "World")
show contains("Hello World", "Python")
show contains("", "")
'''
        self.assertEqual(
            self.assert_execution_parity(source),
            "True\nFalse\nTrue\n"
        )

    def test_interpreter_vm_parity_string_comparison(self):
        source = '''show "apple" == "apple"
show "apple" == "orange"
show "apple" != "orange"
'''
        self.assertEqual(
            self.assert_execution_parity(source),
            "True\nFalse\nTrue\n"
        )
    def assert_input_parity(self, source, responses):
        def execute(use_vm):
            filename = self.work / (
                "input_vm.simple" if use_vm else "input_interpreter.simple"
            )

            with patch("builtins.input", side_effect=responses.copy()) as mocked_input:
                if use_vm:
                    result = self.run_compiled(source, filename)
                else:
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        simple.run(source, filename=str(filename))
                    result = output.getvalue()

            return result, mocked_input.call_args_list

        interpreter_result = execute(False)
        vm_result = execute(True)

        self.assertEqual(interpreter_result, vm_result)
        return interpreter_result[0]

        
    def test_interpreter_vm_parity_text_input(self):
        source = '''ask user for name with "Name: "
show name
'''
        output = self.assert_input_parity(source, ["Ali"])
        self.assertEqual(output, "Ali\n")

    def test_interpreter_vm_parity_number_input(self):
        source = '''ask number for age with "Age: "
show age
'''
        output = self.assert_input_parity(source, ["25"])
        self.assertEqual(output, "25\n")

    def test_interpreter_vm_parity_required_input(self):
        source = '''ask user for name required with "Name: "
show name
'''
        output = self.assert_input_parity(source, ["", "Sara"])
        self.assertEqual(
            output,
            "Name is required. Please enter a value.\nSara\n"
        )

    def test_interpreter_vm_parity_choice_input(self):
        source = '''ask choice for payment from ["Cash", "Card"] with "Payment: "
show payment
'''
        output = self.assert_input_parity(source, ["2"])
        self.assertEqual(output, "1. Cash\n2. Card\nCard\n")

    def test_function(self):
        source = "define function add(a, b):\n    return a + b\nend function\nshow call add(2, 3)\n"
        self.assertEqual(self.run_source(source), "5\n")

    def test_recursive_function(self):
        source = """define function fact(n):
    if n <= 1:
        return 1
    end if
    return n * call fact(n - 1)
end function
show call fact(5)
"""
        self.assertEqual(self.run_source(source), "120\n")

    def test_function_scope(self):
        source = """let value = 100
define function sample():
    let value = 7
    return value
end function
show call sample()
show value
"""
        self.assertEqual(self.run_source(source), "7\n100\n")

    def test_list_add_remove(self):
        source = "let xs = [1, 2]\nadd 3 to xs\nremove 2 from xs\nshow xs\n"
        self.assertEqual(self.run_source(source), "[1, 3]\n")

    def test_list_insert(self):
        source = "let xs = [1, 3]\ninsert 2 at 1 in xs\nshow xs\n"
        self.assertEqual(self.run_source(source), "[1, 2, 3]\n")

    def test_list_search(self):
        source = "let xs = [4, 8, 12]\nshow contains(xs, 8)\nshow index_of(xs, 12)\n"
        self.assertEqual(self.run_source(source), "True\n2\n")

    def test_compact_list_methods(self):
        source = """let xs = [1, 3]
xs.append(4)
xs.insert(1, 2)
show xs
show xs.index(4)
show xs.contains(2)
xs.remove(3)
show xs
"""
        self.assertEqual(self.run_source(source), "[1, 2, 3, 4]\n3\nTrue\n[1, 2, 4]\n")

    def test_dictionary_index_and_update(self):
        source = 'let d = {"name": "Ali"}\nset d["score"] to 99\nshow d["score"]\n'
        self.assertEqual(self.run_source(source), "99\n")

    def test_dictionary_compact_methods(self):
        source = """let d = {"x": 1}
d.set("y", 2)
show d.get("y")
d.remove("x")
show d
"""
        self.assertEqual(self.run_source(source), "2\n{'y': 2}\n")

    def test_dictionary_natural_remove(self):
        source = 'let d = {"x": 1, "y": 2}\nremove "x" from d\nshow d\n'
        self.assertEqual(self.run_source(source), "{'y': 2}\n")

    def test_module_namespace_isolated(self):
        (self.work / "mod.simple").write_text('let secret = "module"\nset pi to 3.14\n', encoding="utf-8")
        source = 'let secret = "main"\nimport mod\nshow mod.pi\nshow secret\n'
        self.assertEqual(self.run_source(source, self.work / "main.simple"), "3.14\nmain\n")

    def test_module_alias_and_function(self):
        (self.work / "math.simple").write_text(
            "define function square(n):\n    return n * n\nend function\nset pi to 3.14\n",
            encoding="utf-8",
        )
        source = "import math as m\nshow m.pi\nshow call m.square(5)\n"
        self.assertEqual(self.run_source(source, self.work / "main.simple"), "3.14\n25\n")

    def test_module_function_as_expression(self):
        (self.work / "math.simple").write_text(
            "define function square(n):\n    return n * n\nend function\n",
            encoding="utf-8",
        )
        source = "import math\nlet result = call math.square(6)\nshow result\n"
        self.assertEqual(self.run_source(source, self.work / "main.simple"), "36\n")

    def test_nested_import(self):
        (self.work / "inner.simple").write_text(
            "define function twice(n):\n    return n * 2\nend function\n", encoding="utf-8"
        )
        (self.work / "outer.simple").write_text(
            'import inner\nset label to "outer"\n', encoding="utf-8"
        )
        source = "import outer\nshow outer.label\nshow call outer.inner.twice(21)\n"
        self.assertEqual(self.run_source(source, self.work / "main.simple"), "outer\n42\n")

    def test_repeated_import_alias(self):
        (self.work / "mod.simple").write_text("set value to 7\n", encoding="utf-8")
        source = "import mod as first\nimport mod as second\nshow first.value\nshow second.value\n"
        self.assertEqual(self.run_source(source, self.work / "main.simple"), "7\n7\n")

    def test_circular_imports(self):
        (self.work / "a.simple").write_text('import b\nset a_value to "A"\n', encoding="utf-8")
        (self.work / "b.simple").write_text('import a\nset b_value to "B"\n', encoding="utf-8")
        source = "import a\nshow a.a_value\nshow a.b.b_value\n"
        self.assertEqual(self.run_source(source, self.work / "main.simple"), "A\nB\n")

    def test_compiled_vm_parity(self):
        (self.work / "math.simple").write_text(
            "define function square(n):\n    return n * n\nend function\nset pi to 3.14\n",
            encoding="utf-8",
        )
        source = """import math as m
let nums = [10, 20]
nums.insert(1, 15)
show m.pi
show call m.square(5)
show nums
"""
        direct = self.run_source(source, self.work / "main.simple")
        compiled = self.run_compiled(source, self.work / "main.simple")
        self.assertEqual(compiled, direct)
        import json
        bytecode = json.loads((self.work / "main.sbc").read_text(encoding="utf-8"))
        opcodes = {item["opcode"] for item in bytecode["instructions"]}
        self.assertIn("IMPORT_MODULE", opcodes)
        self.assertIn("GET_MEMBER", opcodes)
        self.assertIn("CALL", opcodes)

    def test_compiled_relative_nested_import(self):
        (self.work / "sub").mkdir()
        (self.work / "sub" / "mod.simple").write_text("set value to 88\n", encoding="utf-8")
        source = 'import "sub/mod.simple" as m\nshow m.value\n'
        self.assertEqual(self.run_compiled(source, self.work / "main.simple"), "88\n")

    def assert_execution_parity(self, source, filename=None, extra_files=None):
        """Require the interpreter and compiled VM to produce identical output."""
        filename = Path(filename or (self.work / "parity.simple"))
        filename.parent.mkdir(parents=True, exist_ok=True)
        for relative_name, content in (extra_files or {}).items():
            target = filename.parent / relative_name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        direct = self.run_source(source, filename)
        compiled = self.run_compiled(source, filename)
        self.assertEqual(compiled, direct)
        return direct

    def test_interpreter_vm_parity_arithmetic_and_comparisons(self):
        source = """let total = (12 + 8) * 2
show total
show total > 30
show total == 40
"""
        self.assertEqual(self.assert_execution_parity(source), "40\nTrue\nTrue\n")

    def test_interpreter_vm_parity_negative_numbers(self):
        source = """show -10
show -10 + 4
show -5 * 3
"""
        self.assertEqual(
            self.assert_execution_parity(source),
            "-10\n-6\n-15\n"
        )

    def test_interpreter_vm_parity_decimal_arithmetic(self):
        source = """show 1.5 + 2.5
show 5.0 / 2.0
show 0.1 + 0.2
"""
        self.assertEqual(
            self.assert_execution_parity(source),
            "4.0\n2.5\n0.30000000000000004\n"
        )

    def test_interpreter_vm_parity_modulo(self):
        source = """show 10 % 3
show 20 % 5
show -10 % 3
"""
        self.assertEqual(
            self.assert_execution_parity(source),
            "1\n0\n2\n"
        )

    def test_interpreter_vm_parity_large_integers(self):
        source = """let value = 999999999999999999
show value + 1
show value * 2
"""
        self.assertEqual(
            self.assert_execution_parity(source),
            "1000000000000000000\n1999999999999999998\n"
        )


    def test_interpreter_vm_parity_nested_calls_and_recursion(self):
        source = """define function double(n):
    return n * 2
end function
define function factorial(n):
    if n <= 1:
        return 1
    end if
    return n * call factorial(n - 1)
end function
show call double(call factorial(5))
"""
        self.assertEqual(self.assert_execution_parity(source), "240\n")

    def test_interpreter_vm_parity_nested_loops_break_and_continue(self):
        source = """let total = 0
for each outer in [1, 2, 3]:
    for each inner in [1, 2, 3]:
        if inner == 2:
            continue
        end if
        if outer == 3:
            break
        end if
        set total to total + outer * inner
    end for
end for
show total
"""
        self.assertEqual(self.assert_execution_parity(source), "12\n")

    def test_interpreter_vm_parity_list_and_dictionary_operations(self):
        source = '''let xs = [3, 1]
xs.append(2)
xs.insert(1, 4)
xs.remove(3)
let scores = {"first": 10}
scores.set("second", 20)
show xs
show scores.get("second")
show scores
'''
        expected = "[4, 1, 2]\n20\n{'first': 10, 'second': 20}\n"
        self.assertEqual(self.assert_execution_parity(source), expected)

    def test_interpreter_vm_parity_imported_nested_module_function(self):
        source = """import outer as package
show package.label
show call package.inner.twice(21)
"""
        extra_files = {
            "outer.simple": 'import inner\nset label to "package"\n',
            "inner.simple": "define function twice(n):\n    return n * 2\nend function\n",
        }
        self.assertEqual(
            self.assert_execution_parity(source, extra_files=extra_files),
            "package\n42\n",
        )

    def test_missing_module_error(self):
        with self.assertRaises(simple.SimpleError) as caught:
            self.run_source("import does_not_exist\n", self.work / "main.simple")
        self.assertIn("Module not found", str(caught.exception))

    def test_english_comparisons_accept_numeric_right_operand(self):
        cases = [
            ("show 3 less than 5\n", "True\n"),
            ("show 7 greater than 5\n", "True\n"),
            ("show 3 less than or equal to 5\n", "True\n"),
            ("show 7 greater than or equal to 5\n", "True\n"),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(self.run_source(source), expected)

    def test_runtime_error_has_file_and_line(self):
        with self.assertRaises(simple.SimpleError) as caught:
            self.run_source("show 1\nshow missing\n", self.work / "main.simple")
        self.assertIn("main.simple:2", str(caught.exception))

    def test_bytecode_version_matches_current(self):
        source_file = self.work / "simple_program.simple"
        source_file.write_text("show 1\n", encoding="utf-8")
        simple.Compiler().compile_file(source_file)
        import json
        program = json.loads(source_file.with_suffix(".sbc").read_text(encoding="utf-8"))
        self.assertEqual(program["version"], simple.BYTECODE_VERSION)
        self.assertEqual(program["source_path"], str(source_file.resolve()))

    def test_native_collection_and_builtin_opcodes(self):
        source = """let numbers = [10, 30]
insert 20 at 1 in numbers
add 40 to numbers
remove 10 from numbers
numbers.append(50)
show numbers.index(20)
show contains(numbers, 40)
let student = {"score": 90}
set student["score"] to 99
show student["score"]
"""
        filename = self.work / "native.simple"
        filename.write_text(source, encoding="utf-8")
        direct_output = self.run_source(source, filename)
        bytecode_path = simple.Compiler().compile_file(filename)
        import json
        program = json.loads(bytecode_path.read_text(encoding="utf-8"))
        opcodes = {item["opcode"] for item in program["instructions"]}
        self.assertTrue({"LIST_OPERATION", "METHOD_CALL", "BUILTIN", "SET_INDEX", "POP"}.issubset(opcodes))
        self.assertNotIn("EXECUTE_AST", opcodes)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            simple.run_bytecode(bytecode_path)
        self.assertEqual(output.getvalue(), "0\nTrue\n99\n")
        self.assertEqual(output.getvalue(), direct_output)

    def test_compiled_dictionary_methods_and_builtins(self):
        source = """let record = {"name": "Ali", "score": 90}
record.set("grade", "A")
show record.get("grade")
show record.keys()
show record.values()
record.remove("score")
show type_of(record)
show to_text(42)
show to_number("43")
show keys(record)
show values(record)
"""
        filename = self.work / "dictionary_native.simple"
        filename.write_text(source, encoding="utf-8")
        direct = self.run_source(source, filename)
        bytecode = simple.Compiler().compile_file(filename)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            simple.run_bytecode(bytecode)
        self.assertEqual(output.getvalue(), direct)
        self.assertEqual(
            output.getvalue(),
            "A\n['name', 'score', 'grade']\n['Ali', 90, 'A']\ndictionary\n42\n43\n['name', 'grade']\n['Ali', 'A']\n",
        )

    def test_bytecode_rejects_unknown_opcode(self):
        import json
        filename = self.work / "bad.sbc"
        filename.write_text(json.dumps({
            "format": "SIMPLE_BYTECODE", "version": simple.BYTECODE_VERSION, "vm": "SIMPLE_STACK_VM",
            "instructions": [{"opcode": "RUN_ARBITRARY_CODE"}],
        }), encoding="utf-8")
        with self.assertRaises(simple.SimpleError) as caught:
            simple.load_bytecode(filename)
        self.assertIn("unknown or malformed instruction", str(caught.exception))

    def test_bytecode_rejects_invalid_jump(self):
        import json
        filename = self.work / "bad_jump.sbc"
        filename.write_text(json.dumps({
            "format": "SIMPLE_BYTECODE", "version": simple.BYTECODE_VERSION, "vm": "SIMPLE_STACK_VM",
            "instructions": [{"opcode": "JUMP", "operand": 99}],
        }), encoding="utf-8")
        with self.assertRaises(simple.SimpleError) as caught:
            simple.load_bytecode(filename)
        self.assertIn("bad jump target", str(caught.exception))

    def test_disassemble_command(self):
        import subprocess
        source = self.work / "inspect.simple"
        source.write_text("show 7\n", encoding="utf-8")
        bytecode = simple.Compiler().compile_file(source)
        result = subprocess.run(
            ["python3", str(ROOT / "simple.py"), "disassemble", str(bytecode)],
            capture_output=True, text=True, check=True,
        )
        self.assertIn(f"SIMPLE bytecode v{simple.BYTECODE_VERSION}", result.stdout)
        self.assertIn("PUSH_CONST 7", result.stdout)
        self.assertIn("PRINT", result.stdout)



    def test_do_while_executes_at_least_once(self):
        source = '''let count = 0
do:
    increase count by 1
while false
end do
show count
'''
        self.assertEqual(self.run_source(source), "1\n")

    def test_do_while_repeats_until_condition_false(self):
        source = '''let count = 0
do:
    increase count by 1
    show count
while count < 3
end do
'''
        self.assertEqual(self.run_source(source), "1\n2\n3\n")

    def test_do_while_compiled_vm(self):
        source = '''let count = 0
do:
    increase count by 1
while count < 3
end do
show count
'''
        self.assertEqual(self.run_compiled(source, self.work / "do_while.simple"), "3\n")

    def test_do_while_break_and_continue(self):
        source = '''let count = 0
do:
    increase count by 1
    if count == 2:
        continue
    end if
    if count == 4:
        break
    end if
    show count
while count < 10
end do
'''
        self.assertEqual(self.run_source(source), "1\n3\n")

    def test_nested_do_while(self):
        source = '''let outer = 0
let inner = 0
do:
    increase outer by 1
    inner = 0
    do:
        increase inner by 1
    while inner < 2
    end do
while outer < 2
end do
show outer
show inner
'''
        self.assertEqual(self.run_source(source), "2\n2\n")

    def test_do_while_break_and_continue_compiled_vm(self):
        source = """let count = 0
do:
    increase count by 1
    if count == 2:
        continue
    end if
    if count == 4:
        break
    end if
    show count
while count < 10
end do
"""
        self.assertEqual(self.run_compiled(source, self.work / "do_while_control.simple"), "1\n3\n")

    def test_nested_do_while_compiled_vm(self):
        source = '''let outer = 0
let inner = 0
do:
    increase outer by 1
    inner = 0
    do:
        increase inner by 1
    while inner < 2
    end do
while outer < 2
end do
show outer + inner
'''
        self.assertEqual(self.run_compiled(source, self.work / "nested_do_while.simple"), "4\n")


    def test_interpreter_vm_parity_numeric_range_validation(self):
        source = '''ask number for score between 1 and 10 with "Score: "
show score
'''
        output = self.assert_input_parity(source, ["not-a-number", "0", "11", "5"])
        self.assertEqual(
            output,
            "Invalid number for 'score'. Please enter a valid number.\n"
            "Score must be at least 1. Please try again.\n"
            "Score must be at most 10. Please try again.\n"
            "5\n",
        )

    def test_interpreter_vm_parity_custom_validation_function(self):
        source = """define validation adult(age):
    if age >= 18:
        return true
    else:
        return false
    end if
end validation
ask number for age using adult with "Age: " otherwise show "You must be at least 18."
show age
"""
        output = self.assert_input_parity(source, ["16", "21"])
        self.assertEqual(output, "You must be at least 18.\n21\n")


if __name__ == "__main__":
    unittest.main()
