"""Kiểm thử SECRET_KEY: production (HTTPS=1) bắt buộc có key cố định, chạy thử trên máy thì vẫn được.

Chạy từ thư mục QuickOrder:
    python -m unittest tests.test_secret_key -v
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def import_app(**env):
    """Nạp app trong tiến trình riêng với biến môi trường cho trước; trả về (mã thoát, stderr)."""
    with tempfile.TemporaryDirectory() as tmp:
        base = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "HTTPS")}
        base.update(QO_DB=os.path.join(tmp, "t.db"), **env)
        done = subprocess.run([sys.executable, "-c", "import app"], cwd=ROOT, env=base,
                              capture_output=True, text=True, timeout=60)
    return done.returncode, done.stderr


class SecretKeyTests(unittest.TestCase):
    def test_https_without_key_refuses_to_start(self):
        code, err = import_app(HTTPS="1")
        self.assertNotEqual(code, 0)
        self.assertIn("SECRET_KEY", err)

    def test_https_with_short_key_refuses_to_start(self):
        code, _ = import_app(HTTPS="1", SECRET_KEY="ngan")
        self.assertNotEqual(code, 0)

    def test_https_with_long_key_starts(self):
        code, err = import_app(HTTPS="1", SECRET_KEY="k" * 32)
        self.assertEqual(code, 0, err)

    def test_local_dev_without_key_still_starts(self):
        code, err = import_app()
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main()
