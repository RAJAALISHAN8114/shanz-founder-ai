import unittest

from app import JobError, OutputLimit, PythonJob, run_operation


class PythonSandboxTests(unittest.TestCase):
    def test_basic_variables_loops_and_output(self):
        result = PythonJob(
            "total = 0\n"
            "for i in range(5):\n"
            "    total += i\n"
            "print('sum', total)\n"
        ).run()
        self.assertEqual(result["stdout"], "sum 10\n")
        self.assertEqual(result["variables"]["total"], 10)
        self.assertLessEqual(result["steps"], 20000)

    def test_conditional_and_list_values(self):
        result = PythonJob(
            "values = [1, 2, 3]\n"
            "if sum(values) == 6:\n"
            "    print(sorted(values))\n"
        ).run()
        self.assertEqual(result["stdout"], "[1, 2, 3]\n")

    def test_import_is_rejected(self):
        with self.assertRaises(JobError):
            PythonJob("import os\n").run()

    def test_attribute_access_is_rejected(self):
        with self.assertRaises(JobError):
            PythonJob("print((1).__class__)\n").run()

    def test_infinite_loop_is_bounded(self):
        with self.assertRaises(JobError):
            PythonJob("while True:\n    x = 1\n").run()

    def test_output_capture_is_bounded(self):
        job = PythonJob("for i in range(1000):\n    print('x' * 1000)\n")
        with self.assertRaises(OutputLimit):
            job.run()
        self.assertLessEqual(job.output_bytes, 16384)

    def test_math_operation_uses_interpreter(self):
        result = run_operation("math.calculate", {"expression": "2 + 3 * 4"})
        self.assertEqual(result["stdout"], "14\n")

    def test_code_size_limit(self):
        with self.assertRaises(JobError):
            run_operation("python.execute", {"code": "x = 1\n" * 1000})


if __name__ == "__main__":
    unittest.main()
