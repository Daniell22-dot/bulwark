import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class BackendApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.patches = patch.multiple(
            main,
            DB_PATH=Path(self.temp_dir.name) / "test.db",
            BULWARK_API_KEY="test-api-key",
        )
        self.patches.start()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.patches.stop()
        self.temp_dir.cleanup()

    def test_telemetry_scan_dashboard_and_aggregate_routes_require_key(self):
        requests = (
            ("post", "/telemetry", {"agent_id": "agent-1", "events": []}),
            ("post", "/scan", {"target": "https://example.test"}),
            ("get", "/api/dashboard", None),
            ("get", "/api/telemetry/summary", None),
            ("get", "/api/telemetry/alerts", None),
        )
        for method, path, body in requests:
            response = getattr(self.client, method)(path, json=body) if body else getattr(self.client, method)(path)
            self.assertEqual(response.status_code, 401, path)

    def test_authenticated_ingest_and_aggregates_do_not_expose_identifiers(self):
        headers = {"X-API-Key": "test-api-key"}
        response = self.client.post(
            "/telemetry",
            headers=headers,
            json={
                "agent_id": "private-agent-1",
                "host": "private-host",
                "ip": "192.0.2.10",
                "events": [
                    {"type": "canary_trip", "severity": "critical", "message": "secret detail"}
                ],
            },
        )
        self.assertEqual(response.status_code, 200)

        scan = self.client.post(
            "/scan",
            headers=headers,
            json={"target": "https://example.test", "scan_type": "web"},
        )
        self.assertEqual(scan.status_code, 200)
        self.assertEqual(scan.json()["status"], "recorded")

        summary = self.client.get("/api/telemetry/summary", headers=headers)
        alerts = self.client.get("/api/telemetry/alerts", headers=headers)
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json()["active_agents"], 1)
        self.assertEqual(summary.json()["events_by_severity"], {"critical": 1})
        self.assertNotIn("private-agent-1", summary.text)
        self.assertNotIn("private-host", summary.text)
        self.assertNotIn("192.0.2.10", summary.text)
        self.assertEqual(alerts.json()["critical_count"], 1)
        self.assertNotIn("secret detail", alerts.text)

    def test_protected_routes_are_disabled_without_configured_key(self):
        with patch.object(main, "BULWARK_API_KEY", None):
            response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
