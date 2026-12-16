import sys
import unittest
from pathlib import Path

from flask import Flask, jsonify

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auth import issue_access_token, require_roles


class BearerAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(
            SECRET_KEY="test-secret-key-that-is-long-enough",
            ACCESS_TOKEN_TTL_SECONDS=3600,
            TESTING=True,
        )

        @self.app.get("/citizen")
        @require_roles("citizen")
        def citizen():
            from flask import g
            return jsonify({"subject": g.current_principal["sub"]})

        @self.app.get("/admin")
        @require_roles("admin")
        def admin():
            return jsonify({"ok": True})

        self.client = self.app.test_client()

    def token(self, role="citizen", subject="42"):
        with self.app.app_context():
            return issue_access_token(subject=subject, role=role)

    def test_missing_token_is_rejected(self):
        response = self.client.get("/citizen")
        self.assertEqual(response.status_code, 401)

    def test_malformed_token_is_rejected(self):
        response = self.client.get(
            "/citizen", headers={"Authorization": "Bearer not-a-valid-token"}
        )
        self.assertEqual(response.status_code, 401)

    def test_valid_role_can_access_route(self):
        response = self.client.get(
            "/citizen", headers={"Authorization": f"Bearer {self.token()}"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["subject"], "42")

    def test_wrong_role_is_forbidden(self):
        response = self.client.get(
            "/admin", headers={"Authorization": f"Bearer {self.token('citizen')}"}
        )
        self.assertEqual(response.status_code, 403)

    def test_expired_token_is_rejected(self):
        token = self.token()
        self.app.config["ACCESS_TOKEN_TTL_SECONDS"] = -1
        response = self.client.get(
            "/citizen", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(response.status_code, 401)

    def test_admin_role_can_access_admin_route(self):
        response = self.client.get(
            "/admin", headers={"Authorization": f"Bearer {self.token('admin')}"}
        )
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
