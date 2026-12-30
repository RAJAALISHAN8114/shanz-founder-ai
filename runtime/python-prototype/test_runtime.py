import unittest
from runtime import Rejected, execute_expression


class RuntimeTests(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(execute_expression("(12 + 8) * 2"), 40)

    def test_collections(self):
        self.assertEqual(execute_expression("[1, 2, 3]"), [1, 2, 3])

    def test_comparison(self):
        self.assertTrue(execute_expression("10 > 3 and 4 == 4"))

    def test_rejects_function_calls(self):
        with self.assertRaises(Rejected):
            execute_expression("__import__('os').system('id')")

    def test_rejects_attribute_access(self):
        with self.assertRaises(Rejected):
            execute_expression("(1).__class__")

    def test_rejects_oversized_expression(self):
        with self.assertRaises(Rejected):
            execute_expression("1" * 4001)


if __name__ == "__main__":
    unittest.main()
