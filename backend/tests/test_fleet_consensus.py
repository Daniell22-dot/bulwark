import importlib.util
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing


SCRIPT = Path(__file__).resolve().parents[1] / "fleet_consensus.py"
SPEC = importlib.util.spec_from_file_location("fleet_consensus", SCRIPT)
fleet_consensus = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fleet_consensus)


class FleetConsensusTests(unittest.TestCase):
    def test_missing_private_inputs_do_not_create_empty_snapshot(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(FileNotFoundError):
                fleet_consensus.run_consensus(temp_dir)
            self.assertFalse((Path(temp_dir) / "fleet_consensus.json").exists())

    def test_public_export_omits_agent_ids_and_fleet_only_ips(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            with closing(sqlite3.connect(directory / "threat_intel.db")) as conn, conn:
                conn.execute(
                    "CREATE TABLE threat_ips (ip TEXT, consensus_score INTEGER, feeds TEXT, max_severity TEXT)"
                )
                conn.execute(
                    "INSERT INTO threat_ips VALUES (?, ?, ?, ?)",
                    ("198.51.100.1", 2, '["feed-a"]', "high"),
                )
            with closing(sqlite3.connect(directory / "telemetry.db")) as conn, conn:
                conn.execute(
                    "CREATE TABLE telemetry (received_at TEXT, agent_id TEXT, events_json TEXT)"
                )
                received_at = datetime.now(timezone.utc).isoformat()
                for agent in ("private-agent-a", "private-agent-b"):
                    events = [
                        {"metadata": {"remote_ip": "198.51.100.1"}},
                        {"metadata": {"remote_ip": "203.0.113.77"}},
                    ]
                    conn.execute(
                        "INSERT INTO telemetry VALUES (?, ?, ?)",
                        (received_at, agent, json.dumps(events)),
                    )

            export = fleet_consensus.run_consensus(temp_dir)
            serialized = json.dumps(export)

            self.assertTrue(export["stats"]["fleet_data_available"])
            self.assertEqual(export["enriched_threats"]["198.51.100.1"]["fleet_sightings"], 2)
            self.assertNotIn("fleet_agents", export["enriched_threats"]["198.51.100.1"])
            self.assertNotIn("agents_reporting", export["stats"])
            self.assertNotIn("private-agent-a", serialized)
            self.assertNotIn("203.0.113.77", serialized)


if __name__ == "__main__":
    unittest.main()
