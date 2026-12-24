import importlib.util
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse


SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "build-osint.py"
SPEC = importlib.util.spec_from_file_location("build_osint", SCRIPT)
build_osint = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_osint)


class OsintBuilderTests(unittest.TestCase):
    def test_nvd_query_requests_recent_results_sorted_newest_first(self):
        now = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)
        query = parse_qs(urlparse(build_osint.nvd_recent_url(now)).query)

        self.assertEqual(query["pubStartDate"], ["2026-10-28T12:00:00.000Z"])
        self.assertEqual(query["pubEndDate"], ["2026-11-27T12:00:00.000Z"])
        self.assertEqual(query["sortBy"], ["published"])
        self.assertEqual(query["sortOrder"], ["desc"])
        self.assertEqual(query["resultsPerPage"], ["200"])

    def test_nvd_parser_returns_newest_items_first(self):
        data = {
            "totalResults": 2,
            "vulnerabilities": [
                {"cve": {"id": "CVE-2024-0001", "published": "2024-01-01T00:00:00.000"}},
                {"cve": {"id": "CVE-2026-0001", "published": "2026-11-26T00:00:00.000"}},
            ],
        }

        total, items = build_osint.parse_nvd(json.dumps(data))

        self.assertEqual(total, 2)
        self.assertEqual([item["id"] for item in items], ["CVE-2026-0001", "CVE-2024-0001"])


if __name__ == "__main__":
    unittest.main()
