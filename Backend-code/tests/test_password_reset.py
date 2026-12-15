import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from password_reset import (
    generate_reset_code,
    hash_reset_code,
    is_valid_new_password,
    verify_reset_code,
)


class PasswordResetHelperTests(unittest.TestCase):
    def test_generated_code_is_six_digits(self):
        code = generate_reset_code()
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

    def test_code_is_hashed_and_verifiable(self):
        code = "042816"
        stored_hash = hash_reset_code(code, "test-secret")
        self.assertNotEqual(stored_hash, code)
        self.assertTrue(verify_reset_code(code, stored_hash, "test-secret"))
        self.assertFalse(verify_reset_code("042817", stored_hash, "test-secret"))
        self.assertFalse(verify_reset_code(code, stored_hash, "different-secret"))

    def test_invalid_values_do_not_verify(self):
        self.assertFalse(verify_reset_code(None, "a" * 64, "test-secret"))
        self.assertFalse(verify_reset_code("123456", None, "test-secret"))

    def test_password_policy(self):
        self.assertTrue(is_valid_new_password("correct-horse-battery"))
        self.assertFalse(is_valid_new_password("short"))
        self.assertFalse(is_valid_new_password("x" * 129))
        self.assertFalse(is_valid_new_password(None))


if __name__ == "__main__":
    unittest.main()
