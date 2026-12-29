import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app import app
from backend.auth import attempts, database

class AuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"JANVICHAR_DB": str(Path(self.temp.name) / "test.sqlite3")})
        self.env.start()
        attempts.clear()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.env.stop()
        self.temp.cleanup()

    def test_signup_login_logout_and_profile(self):
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        payload = {"name": "Test User", "email": "test@example.com", "password": "long test password"}
        response = self.client.post("/auth/signup", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertEqual(self.client.get("/auth/me").json()["email"], payload["email"])
        with database() as db:
            stored = db.execute("SELECT password_hash FROM users").fetchone()[0]
            self.assertNotEqual(stored, payload["password"])
        self.assertEqual(self.client.post("/auth/plan", json={"plan": "pro", "period": "annual"}).status_code, 200)
        self.assertEqual(self.client.get("/auth/me").json()["billing_period"], "annual")
        self.assertEqual(self.client.post("/auth/logout", json={}).status_code, 200)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.client.post("/auth/login", json={"email": payload["email"], "password": "wrong"}).status_code, 401)
        self.assertEqual(self.client.post("/auth/login", json=payload).status_code, 200)
        self.assertEqual(self.client.post("/auth/profile", json={"name": "Updated"}).status_code, 200)
        self.assertEqual(self.client.get("/auth/me").json()["name"], "Updated")

    def test_origin_and_protected_routes(self):
        self.assertEqual(self.client.get("/analysis-history").status_code, 401)
        self.assertEqual(self.client.post("/analyze", json={"platform": "youtube", "input": "x"}).status_code, 401)
        response = self.client.post("/auth/signup", headers={"Origin": "https://other.example"},
                                    json={"name": "Test", "email": "test@example.com", "password": "long test password"})
        self.assertEqual(response.status_code, 403)

    def test_public_demo_login(self):
        with TestClient(app) as client:
            credentials = {"email": "demo@example.com", "password": "JanVicharDemo2026!"}
            self.assertEqual(client.post("/auth/login", json=credentials).status_code, 200)
            self.assertEqual(client.get("/auth/me").json()["email"], credentials["email"])
            self.assertEqual(client.post("/auth/profile", json={"name": "Changed"}).status_code, 403)
            self.assertEqual(client.post("/auth/plan", json={"plan": "pro"}).status_code, 403)
            self.assertEqual(client.post("/auth/password", json={"current_password": credentials["password"],
                                                               "new_password": "another long password"}).status_code, 403)
            self.assertEqual(client.post("/auth/signup", json={**credentials, "name": "Other"}).status_code, 409)

if __name__ == "__main__":
    unittest.main()
