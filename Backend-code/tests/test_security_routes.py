import base64
import os
import shutil
import sys
import tempfile
import unittest
import re
from datetime import datetime, timedelta
from unittest.mock import patch
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

TEST_PRIVATE_DIR = tempfile.mkdtemp(prefix="alaas-private-evidence-")
os.environ["FLASK_SECRET_KEY"] = "route-test-secret-key-that-is-long-enough"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["PRIVATE_EVIDENCE_DIR"] = TEST_PRIVATE_DIR
os.environ.pop("GROQ_API_KEY", None)

from password_reset import hash_reset_code

from app import (
    app,
    db,
    Authority,
    EmailVerificationChallenge,
    NotificationOutbox,
    ProcessedEmail,
    Report,
    ResolvedComplaint,
    User,
    UserComplaint,
)
from auth import issue_access_token


def create_authority(name, email):
    authority = Authority(
        name=name,
        email=email,
        password_hash="unused-test-hash",
        state="Kerala",
    )
    db.session.add(authority)
    db.session.commit()
    return authority


def bearer_token(subject, role, token_version=0):
    return issue_access_token(
        subject=subject,
        role=role,
        token_version=token_version,
    )


class SecurityRouteIntegrationTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, PROPAGATE_EXCEPTIONS=True)
        with app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_evidence_routes_require_authority_token(self):
        response = self.client.get("/complaints")
        self.assertEqual(response.status_code, 401)

        response = self.client.post("/complaints", json={})
        self.assertEqual(response.status_code, 401)

    def test_authority_cannot_read_another_authoritys_evidence(self):
        with app.app_context():
            owner = create_authority("Owner Authority", "owner@example.com")
            other = create_authority("Other Authority", "other@example.com")
            report = Report(
                title="Evidence",
                description="Private evidence",
                location="Kerala",
                time="2026-12-15T10:00:00",
                image_url=None,
                authority_id=owner.id,
            )
            db.session.add(report)
            db.session.commit()
            report_id = report.id
            other_token = bearer_token(other.id, "authority", other.token_version)

        headers = {"Authorization": f"Bearer {other_token}"}
        listing = self.client.get("/complaints", headers=headers)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.get_json(), [])

        detail = self.client.get(f"/complaints/{report_id}", headers=headers)
        self.assertEqual(detail.status_code, 404)

    def test_evidence_upload_is_private_and_retrieval_is_owner_scoped(self):
        raw_image = b"\x89PNG\r\n\x1a\nroute-test-image"
        encoded = base64.b64encode(raw_image).decode("ascii")
        with app.app_context():
            authority = create_authority("Evidence Authority", "evidence@example.com")
            token = bearer_token(authority.id, "authority", authority.token_version)

        response = self.client.post(
            "/complaints",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": "Test report",
                "description": "Evidence upload test",
                "location": "Kerala",
                "time": "2026-12-15T10:00:00",
                "image_url": encoded,
            },
        )
        self.assertEqual(response.status_code, 201)
        report_id = response.get_json()["complaint_id"]

        with app.app_context():
            report = db.session.get(Report, report_id)
            self.assertIsNotNone(report)
            self.assertRegex(report.image_url, r"^[0-9a-f]{32}\.png$")
            stored_path = Path(TEST_PRIVATE_DIR) / report.image_url
            self.assertTrue(stored_path.is_file())
            self.assertEqual(stored_path.read_bytes(), raw_image)

        image_response = self.client.get(
            f"/complaints/{report_id}/evidence",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response.mimetype, "image/png")
        self.assertEqual(image_response.data, raw_image)
        self.assertEqual(image_response.headers.get("Cache-Control"), "private, no-store")
        self.assertEqual(image_response.headers.get("X-Content-Type-Options"), "nosniff")

        public_response = self.client.get(f"/static/images/{report_id}.png")
        self.assertEqual(public_response.status_code, 404)

    def test_invalid_evidence_payload_is_rejected(self):
        with app.app_context():
            authority = create_authority("Uploader", "uploader@example.com")
            token = bearer_token(authority.id, "authority", authority.token_version)

        response = self.client.post(
            "/complaints",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": "Bad image",
                "description": "Invalid base64",
                "location": "Kerala",
                "time": "2026-12-15T10:00:00",
                "image_url": "not base64!",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_citizen_identity_header_cannot_override_token_subject(self):
        with app.app_context():
            alice = User(
                full_name="Alice",
                username="alice",
                email="alice@example.com",
                password_hash="unused",
            )
            bob = User(
                full_name="Bob",
                username="bob",
                email="bob@example.com",
                password_hash="unused",
            )
            db.session.add_all([alice, bob])
            db.session.flush()
            db.session.add_all([
                UserComplaint(
                    id=101,
                    from_user="alice",
                    subject="Alice complaint",
                    date="2026-12-15",
                    description="Alice's private complaint",
                ),
                UserComplaint(
                    id=102,
                    from_user="bob",
                    subject="Bob complaint",
                    date="2026-12-15",
                    description="Bob's private complaint",
                ),
            ])
            db.session.commit()
            token = bearer_token(alice.id, "citizen", alice.token_version)

        response = self.client.get(
            "/view_user_complaints",
            headers={
                "Authorization": f"Bearer {token}",
                "Username": "bob",
            },
        )
        self.assertEqual(response.status_code, 200)
        subjects = [row["subject"] for row in response.get_json()]
        self.assertEqual(subjects, ["Alice complaint"])

    def test_stale_authority_token_is_rejected(self):
        with app.app_context():
            authority = create_authority("Changed Authority", "changed@example.com")
            token = bearer_token(authority.id, "authority", authority.token_version)
            authority.token_version += 1
            db.session.commit()

        response = self.client.get(
            "/complaints",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 401)

    def test_registration_requires_email_verification_before_login(self):
        fake_gmail = unittest.mock.MagicMock()
        with patch("app.get_gmail", return_value=fake_gmail):
            registration = self.client.post(
                "/register_user",
                json={
                    "full_name": "Verified Citizen",
                    "username": "verified_user",
                    "email": "verified@example.com",
                    "password": "a-secure-password-123",
                },
            )
        self.assertEqual(registration.status_code, 201)
        self.assertTrue(registration.get_json()["verification_required"])
        email_body = fake_gmail.send_message.call_args.kwargs["msg_plain"]
        code = re.search(r"\\b(\\d{6})\\b", email_body).group(1)

        with app.app_context():
            user = User.query.filter_by(username="verified_user").one()
            self.assertFalse(user.email_verified)
            self.assertEqual(EmailVerificationChallenge.query.filter_by(user_id=user.id).count(), 1)

        blocked_login = self.client.post(
            "/login_user",
            json={"username": "verified_user", "password": "a-secure-password-123"},
        )
        self.assertEqual(blocked_login.status_code, 403)

        verified = self.client.post(
            "/email-verification/confirm",
            json={"username": "verified_user", "code": code},
        )
        self.assertEqual(verified.status_code, 200)

        successful_login = self.client.post(
            "/login_user",
            json={"username": "verified_user", "password": "a-secure-password-123"},
        )
        self.assertEqual(successful_login.status_code, 200)
        self.assertTrue(successful_login.get_json()["access_token"])

    def test_email_verification_rejects_invalid_codes_and_locks_after_five_attempts(self):
        with app.app_context():
            user = User(
                full_name="Pending Citizen",
                username="pending_user",
                email="pending@example.com",
                password_hash="unused",
                email_verified=False,
            )
            db.session.add(user)
            db.session.flush()
            challenge = EmailVerificationChallenge(
                user_id=user.id,
                token_hash=hash_reset_code("123456", app.secret_key),
                request_ip_hash="test-ip-hash",
                expires_at=datetime.utcnow() + timedelta(minutes=10),
            )
            db.session.add(challenge)
            db.session.commit()

        for _ in range(5):
            response = self.client.post(
                "/email-verification/confirm",
                json={"username": "pending_user", "code": "000000"},
            )
            self.assertEqual(response.status_code, 400)

        with app.app_context():
            challenge = EmailVerificationChallenge.query.one()
            self.assertEqual(challenge.attempts, 5)

        correct_after_lockout = self.client.post(
            "/email-verification/confirm",
            json={"username": "pending_user", "code": "123456"},
        )
        self.assertEqual(correct_after_lockout.status_code, 400)

    def test_public_ai_endpoint_is_rate_limited(self):
        with patch("app.get_legal_chatbot") as get_chatbot:
            get_chatbot.return_value.generate_response.return_value = "Test legal guidance"
            for _ in range(10):
                response = self.client.post("/ask", json={"question": "What is a contract?"})
                self.assertEqual(response.status_code, 200)
            blocked = self.client.post("/ask", json={"question": "One more question?"})

        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(
            blocked.get_json(),
            {"error": "Rate limit exceeded. Please try again later."},
        )

    def test_resolution_and_notification_are_committed_together(self):
        with app.app_context():
            authority = create_authority("Assigned Authority", "authority@example.com")
            citizen = User(
                full_name="Citizen",
                username="citizen",
                email="citizen@example.com",
                password_hash="unused",
            )
            db.session.add(citizen)
            db.session.flush()
            complaint = UserComplaint(
                id=201,
                from_user="citizen",
                subject="Resolution test",
                date="2026-12-15",
                description="A complaint to resolve",
                status="pending",
            )
            processed = ProcessedEmail(
                id="citizen-201",
                sender="citizen",
                subject="Resolution test",
                date="2026-12-15",
                summary="Summary",
                matches=[],
                status="Pending",
                authority_name=authority.name,
                authority_id=authority.id,
                user_complaint_id=complaint.id,
            )
            db.session.add_all([complaint, processed])
            db.session.commit()
            token = bearer_token(authority.id, "authority", authority.token_version)

        response = self.client.put(
            "/update_authority_complaint_status",
            headers={"Authorization": f"Bearer {token}"},
            json={"complaint_id": "citizen-201", "status": "resolved"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["notification_queued"])

        with app.app_context():
            self.assertIsNone(db.session.get(ProcessedEmail, "citizen-201"))
            self.assertIsNotNone(db.session.get(ResolvedComplaint, "citizen-201"))
            events = NotificationOutbox.query.all()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0].recipient_email, "citizen@example.com")
            self.assertEqual(events[0].status, "pending")


def tearDownModule():
    shutil.rmtree(TEST_PRIVATE_DIR, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
