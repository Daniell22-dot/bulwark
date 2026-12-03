#!/usr/bin/env python3
"""Integration tests for Bulwark build scripts - parser functions."""
import json
import importlib.util
import unittest
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"


def import_module_from_file(module_name, file_path):
    """Import a module from a specific file path."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BlocklistParsersTests(unittest.TestCase):
    """Test the parser functions in build-blocklist.py."""
    
    def _get_blocklist_module(self):
        return import_module_from_file(
            "build_blocklist",
            str(SCRIPTS_DIR / "build-blocklist.py")
        )
    
    def test_netset_parser(self):
        """Test parse_netset function."""
        module = self._get_blocklist_module()
        text = """# FireHOL Level 1
10.0.0.0/8
1.1.1.1/32
# Comment
invalid-line
192.168.0.0/16"""
        result = module.parse_netset(text)
        self.assertIn("10.0.0.0/8", result)
        self.assertIn("192.168.0.0/16", result)
        self.assertNotIn("invalid-line", result)
        self.assertNotIn("# FireHOL Level 1", result)
    
    def test_dshield_parser(self):
        """Test parse_dshield function."""
        module = self._get_blocklist_module()
        # DShield format: IP\tcount\tdate - need at least 3 tab-separated cols
        text = "1.1.1.1\t100\t2024-01-01"
        result = module.parse_dshield(text)
        self.assertIn("1.1.1.1", result)
    
    def test_plain_ips_parser(self):
        """Test parse_plain_ips function."""
        module = self._get_blocklist_module()
        text = "# Comment\n1.1.1.1\n2.2.2.2\ninvalid\n0.0.0.0"
        result = module.parse_plain_ips(text)
        self.assertIn("1.1.1.1/32", result)
        self.assertIn("2.2.2.2/32", result)
        self.assertIn("0.0.0.0/32", result)
    
    def test_drop_parser(self):
        """Test parse_drop function."""
        module = self._get_blocklist_module()
        text = "# Spamhaus DROP\n10.0.0.0/8;hijacked\n172.16.0.0/12;hijacked"
        result = module.parse_drop(text)
        self.assertIn("10.0.0.0/8", result)
        self.assertIn("172.16.0.0/12", result)


class OsintParsersTests(unittest.TestCase):
    """Test the parser functions in build-osint.py."""
    
    def _get_osint_module(self):
        return import_module_from_file(
            "build_osint",
            str(SCRIPTS_DIR / "build-osint.py")
        )
    
    def test_nvd_recent_url(self):
        """Test nvd_recent_url function generates correct URL."""
        module = self._get_osint_module()
        from datetime import datetime, timezone
        now = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
        url = module.nvd_recent_url(now)
        from urllib.parse import urlparse, parse_qs
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query["pubStartDate"], ["2026-10-28T12:00:00.000Z"])
        self.assertEqual(query["pubEndDate"], ["2026-11-27T12:00:00.000Z"])
    
    def test_nvd_parser(self):
        """Test parse_nvd function."""
        module = self._get_osint_module()
        data = {
            "totalResults": 2,
            "vulnerabilities": [
                {"cve": {"id": "CVE-2024-0001", "published": "2024-01-01T00:00:00.000"}},
                {"cve": {"id": "CVE-2026-0001", "published": "2026-11-26T00:00:00.000"}},
            ],
        }
        total, items = module.parse_nvd(json.dumps(data))
        self.assertEqual(total, 2)
        self.assertEqual([item["id"] for item in items], ["CVE-2026-0001", "CVE-2024-0001"])
    
    def test_mitre_attack_parser(self):
        """Test parse_mitre_attack function."""
        module = self._get_osint_module()
        data = {
            "objects": [
                {
                    "type": "attack-pattern",
                    "external_references": [
                        {"source_name": "mitre-attack", "external_id": "T1059"}
                    ],
                    "name": "Command and Control",
                    "kill_chain_phases": [{"phase_name": "execute"}]
                }
            ]
        }
        total, techniques = module.parse_mitre_attack(json.dumps(data))
        self.assertGreaterEqual(total, 1)
        self.assertEqual(techniques[0]["id"], "T1059")
    
    def test_threatfox_parser(self):
        """Test parse_threatfox function."""
        module = self._get_osint_module()
        # Pass as JSON string, not dict
        text = json.dumps({"data": [{"malware": "Emotet"}, {"malware": "TrickBot"}, {"malware": "Emotet"}]})
        total, families = module.parse_threatfox(text)
        self.assertEqual(total, 3)
        family_names = [f["family"] for f in families]
        self.assertIn("emotet", family_names)
    
    def test_otx_parser(self):
        """Test parse_otx function."""
        module = self._get_osint_module()
        # Pass as JSON string with correct structure
        text = json.dumps({"results": [{"indicators": [{"indicator": "1.1.1.1", "type": "ipv4"}, {"indicator": "example.com", "type": "domain"}]}]})
        total, result = module.parse_otx(text)
        self.assertGreater(total, 0)
        # Check that result has the expected keys
        self.assertIn("nets", result) if isinstance(result, dict) else self.assertIn("domains", result)


class KenyaIncidentsParsersTests(unittest.TestCase):
    """Test the parser functions in build-kenya-incidents.py."""
    
    def _get_kenya_module(self):
        return import_module_from_file(
            "build_kenya_incidents",
            str(SCRIPTS_DIR / "build-kenya-incidents.py")
        )
    
    def test_classify(self):
        """Test classify function."""
        module = self._get_kenya_module()
        self.assertEqual(module.classify("1711", "17", 4), "theft")
        self.assertEqual(module.classify("176", "18", 4), "cyber")
        self.assertEqual(module.classify("999", "14", 4), "protest")
    
    def test_severity_for(self):
        """Test severity_for function."""
        module = self._get_kenya_module()
        # Need quad_class as integer, not None
        self.assertEqual(module.severity_for("conflict", 4, None), 4)
        # assault with quad_class >= 4
        self.assertEqual(module.severity_for("assault", 4, None), 3)
        # assault with goldstone <= -7
        self.assertEqual(module.severity_for("assault", None, -7), 4)
    
    def test_make_event_minimal(self):
        """Test make_event function with valid input."""
        module = self._get_kenya_module()
        # Full cols array with all required fields
        cols = [
            "1",  # GLOBALEVENTID
            "20241127",  # Day
            "1711",  # Event code
            "1712",  # Root code
            "17",  # Root code
            "4",  # Quad class
            "-5.0",  # Goldstone
            "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0",
            "0", "KE",  # Country
            "0",  # County
            "0", "0",  # Lat, Lon
            "0", "0", "0", "0", "0", "0", "0",  # ... rest
            "some article",  # Source URL
        ]
        while len(cols) < 61:
            cols.append("0")
        event = module.make_event(cols, "")
        self.assertIsNotNone(event)
        self.assertEqual(event["category"], "theft")
        self.assertEqual(event["categoryLabel"], "Theft / property")