"""Đăng ký chủ quán phải từ chối email sai định dạng (TC-AUTH-07), đồng nhất với đăng ký khách."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def load_app(db_path):
    os.environ["QO_DB"] = db_path
    os.environ["SECRET_KEY"] = "test-secret"
    sys.modules.pop("app", None)
    import app as qo
    return qo


class OwnerRegisterEmailTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.qo = load_app(os.path.join(self.tmp.name, "test.db"))
        self.qo.app.config["TESTING"] = True
        self.client = self.qo.app.test_client()

    def register(self, email):
        return self.client.post("/api/register", json={
            "full_name": "Chủ quán", "email": email, "password": "Matkhau@123"})

    def test_invalid_emails_rejected(self):
        for email in ("abc@", "@abc.vn", "abc", "a b@x.vn", "abc@x", "a@@x.vn"):
            with self.subTest(email=email):
                self.assertEqual(self.register(email).status_code, 400)

    def test_valid_email_accepted(self):
        r = self.register("chu.quan@example.com")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["role"], "owner")


if __name__ == "__main__":
    unittest.main()
