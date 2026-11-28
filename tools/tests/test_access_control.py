import base64
import sys
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "system-runtime" / "backend"))
from access_control import LocalAccessMiddleware


class AccessTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.add_middleware(LocalAccessMiddleware, password="test-only-password")
        @app.get("/cases")
        def cases():
            return {"cases": []}
        @app.post("/cases")
        def create():
            return {"created": True}
        @app.get("/ready")
        def ready():
            return {"ready": True}
        self.client = TestClient(app)
        self.auth = {"Authorization": "Basic " + base64.b64encode(b"owner:test-only-password").decode()}

    def test_unauthenticated_request_cannot_read_cases(self):
        self.assertEqual(self.client.get("/cases").status_code, 401)

    def test_wrong_password_cannot_write_cases(self):
        self.assertEqual(self.client.post("/cases", auth=("owner", "wrong")).status_code, 401)

    def test_authenticated_request_can_read_cases(self):
        self.assertEqual(self.client.get("/cases", headers=self.auth).status_code, 200)

    def test_cross_origin_write_is_blocked(self):
        self.assertEqual(self.client.post("/cases", headers={**self.auth, "Origin": "https://example.invalid"}).status_code, 403)

    def test_readiness_remains_available(self):
        self.assertEqual(self.client.get("/ready").status_code, 200)
