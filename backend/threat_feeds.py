import os
import json
import sqlite3
import hashlib
import ipaddress
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, List, Dict, Set, Optional
from dataclasses import dataclass
import httpx


# ─── Circuit Breaker ───
class CircuitBreaker:
    """Simple circuit breaker pattern to avoid repeated failed API calls."""
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 300):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failures = 0
        self.last_failure_time: Optional[float] = None
        self.state = "closed"  # closed, open, half-open
    
    def record_failure(self):
        self.failures += 1
        self.last_failure_time = datetime.now(timezone.utc).timestamp()
        if self.failures >= self.failure_threshold:
            self.state = "open"
    
    def record_success(self):
        self.failures = 0
        self.state = "closed"
    
    def can_execute(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if datetime.now(timezone.utc).timestamp() - self.last_failure_time > self.recovery_timeout:
                self.state = "half-open"
                return True
            return False
        return True


# ─── ACLED OAuth ───
ACLED_TOKEN_URL = "https://acleddata.com/oauth/token"
ACLED_API_BASE = "https://acleddata.com/api/acled"


def _acled_oauth(token_url: str, username: str, password: str) -> Optional[Dict[str, str]]:
    """Fetch ACLED OAuth access token using password grant."""
    try:
        with httpx.Client(timeout=30) as client:
            data = {
                "username": username,
                "password": password,
                "grant_type": "password",
                "client_id": "acled",
                "scope": "authenticated",
            }
            response = client.post(token_url, data=data)
            if response.status_code == 200:
                token_data = response.json()
                return {
                    "access_token": token_data["access_token"],
                    "refresh_token": token_data.get("refresh_token", ""),
                    "expires_in": token_data.get("expires_in", 86400),
                }
    except Exception as e:
        print(f"ACLED OAuth failed: {e}")
    return None


def acled_api_call(
    access_token: str,
    country: Optional[str] = None,
    event_date: Optional[str] = None,
    event_date_where: Optional[str] = None,
    limit: int = 5000,
    format: str = "json",
) -> Optional[List[Dict[str, Any]]]:
    """Make an ACLED API call with the given access token and filters."""
    try:
        params: Dict[str, Any] = {"_format": format, "limit": limit}
        if country:
            params["country"] = country
        if event_date:
            params["event_date"] = event_date
        if event_date_where:
            params["event_date_where"] = event_date_where
        
        headers = {"Authorization": f"Bearer {access_token}"}
        with httpx.Client(timeout=120) as client:
            response = client.get(ACLED_API_BASE, params=params, headers=headers)
            if response.status_code == 200:
                return response.json().get("data", response.json())
            else:
                print(f"ACLED API call failed: {response.status_code} {response.text}")
    except Exception as e:
        print(f"ACLED API call error: {e}")
    return None


# ─── Threat Feed Sources ───
FEEDS = {
    "firehol_level1": {
        "url": "https://iplists.firehol.org/files/firehol_level1.netset",
        "type": "ipset",
        "description": "FireHOL Level 1 - aggressive attackers",
        "severity": "high"
    },
    "firehol_level2": {
        "url": "https://iplists.firehol.org/files/firehol_level2.netset",
        "type": "ipset",
        "description": "FireHOL Level 2 - known abusive",
        "severity": "medium"
    },
    "firehol_level3": {
        "url": "https://iplists.firehol.org/files/firehol_level3.netset",
        "type": "ipset",
        "description": "FireHOL Level 3 - potential risk",
        "severity": "low"
    },
    "dshield_top10": {
        "url": "https://feeds.dshield.org/top10-2.txt",
        "type": "dshield",
        "description": "DShield Top 10 attacking IPs",
        "severity": "critical"
    },
    "dshield_block": {
        "url": "https://feeds.dshield.org/block.txt",
        "type": "dshield",
        "description": "DShield recommended block list",
        "severity": "high"
    },
    "feodo_tracker": {
        "url": "https://feodotracker.abuse.ch/downloads/ipblocklist_recommended.txt",
        "type": "plain_ips",
        "description": "Feodo Tracker C2 IPs",
        "severity": "critical"
    },
    "et_compromised": {
        "url": "https://rules.emergingthreats.net/blockrules/compromised-ips.txt",
        "type": "plain_ips",
        "description": "Emerging Threats compromised IPs",
        "severity": "high",
        "category": "compromised-hosts",
        "license": "ET Open ruleset"
    },
    "spamhaus_drop": {
        "url": "https://www.spamhaus.org/drop/drop.txt",
        "type": "drop",
        "description": "Spamhaus DROP hijacked networks",
        "severity": "critical",
        "category": "hijacked-networks",
        "license": "Spamhaus DROP terms"
    },
    "tor_exit_nodes": {
        "url": "https://check.torproject.org/torbulkexitlist",
        "type": "plain_ips",
        "description": "Tor Project exit nodes",
        "severity": "medium",
        "category": "anonymisation",
        "license": "Tor Project public list"
    }
}

# ─── Parsers ───
def parse_ipset(content: str) -> List[str]:
    """Parse FireHOL .netset format (CIDR per line, # comments)."""
    ips = []
    for line in content.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            ips.append(line)
    return ips

def parse_dshield(content: str) -> List[str]:
    """Parse DShield format (IP\tcount\tdate...)."""
    ips = []
    for line in content.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "\t" in line:
            ip = line.split("\t")[0].strip()
            if ip and not ip.startswith("#"):
                ips.append(ip)
    return ips

def parse_feodo(content: str) -> List[str]:
    """Parse Feodo Tracker JSON."""
    ips = []
    try:
        data = json.loads(content)
        for entry in data:
            if "ip_address" in entry:
                ips.append(entry["ip_address"])
    except:
        pass
    return ips

def parse_plain_ips(content: str) -> List[str]:
    ips = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            ips.append(str(ipaddress.ip_address(line.split()[0])))
        except (ValueError, IndexError):
            continue
    return ips

def parse_sslbl(content: str) -> List[str]:
    """Parse SSLBL CSV (sha256,listingdate,ip,port,reason)."""
    ips = []
    for line in content.splitlines()[1:]:  # skip header
        parts = line.split(",")
        if len(parts) >= 3:
            ips.append(parts[2].strip())
    return ips


def parse_drop(content: str) -> List[str]:
    nets = []
    for line in content.splitlines():
        value = line.split(";", 1)[0].strip()
        if not value or value.startswith("#"):
            continue
        try:
            nets.append(str(ipaddress.ip_network(value, strict=False)))
        except ValueError:
            continue
    return nets

PARSERS = {
    "ipset": parse_ipset,
    "dshield": parse_dshield,
    "feodo": parse_feodo,
    "plain_ips": parse_plain_ips,
    "sslbl": parse_sslbl,
    "drop": parse_drop,
}

# ─── Core Logic ───
@dataclass
class ThreatIntel:
    feed_name: str
    ips: Set[str]
    severity: str
    fetched_at: str
    source_url: str
    license: str = ""
    category: str = ""

class ThreatFeedIngestor:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = data_dir / "threat_intel.db"
        self._init_db()
        self.circuit_breakers: Dict[str, CircuitBreaker] = {
            name: CircuitBreaker() for name in FEEDS
        }
    
    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS threat_ips (
                    ip TEXT PRIMARY KEY,
                    feeds TEXT NOT NULL,           -- JSON array of feed names
                    severities TEXT NOT NULL,      -- JSON array of severities
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    source_details TEXT            -- JSON with feed metadata
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_severity ON threat_ips(feeds)")
    
    async def fetch_all(self) -> Dict[str, ThreatIntel]:
        results = {}
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            for name, cfg in FEEDS.items():
                if not self.circuit_breakers[name].can_execute():
                    print(f"SKIP {name}: circuit breaker open")
                    continue
                try:
                    resp = await client.get(cfg["url"])
                    resp.raise_for_status()
                    parser = PARSERS.get(cfg["type"])
                    if parser:
                        ips = set(parser(resp.text))
                        self.circuit_breakers[name].record_success()
                        results[name] = ThreatIntel(
                            feed_name=name,
                            ips=ips,
                            severity=cfg["severity"],
                            fetched_at=datetime.now(timezone.utc).isoformat(),
                            source_url=cfg["url"],
                            license=cfg.get("license", ""),
                            category=cfg.get("category", "")
                        )
                        print(f"OK {name}: {len(ips)} IPs")
                    else:
                        print(f"FAIL {name}: no parser for type {cfg['type']}")
                        self.circuit_breakers[name].record_failure()
                except Exception as e:
                    print(f"FAIL {name}: {e}")
                    self.circuit_breakers[name].record_failure()
        return results
    
    def merge_and_store(self, results: Dict[str, ThreatIntel]) -> Dict:
        """Merge all feeds into unified threat DB with consensus scoring."""
        ip_meta: Dict[str, Dict] = {}
        
        for name, intel in results.items():
            for ip in intel.ips:
                if ip not in ip_meta:
                    ip_meta[ip] = {
                        "feeds": [],
                        "severities": [],
                        "first_seen": intel.fetched_at,
                        "last_seen": intel.fetched_at,
                        "sources": {}
                    }
                meta = ip_meta[ip]
                meta["feeds"].append(name)
                meta["severities"].append(intel.severity)
                meta["last_seen"] = intel.fetched_at
                meta["sources"][name] = {
                    "severity": intel.severity,
                    "url": intel.source_url,
                    "license": intel.license,
                    "category": intel.category
                }
        
        # Consensus scoring
        consensus = {}
        for ip, meta in ip_meta.items():
            feed_count = len(set(meta["feeds"]))
            severity_weights = {"critical": 4, "high": 3, "medium": 2, "low": 1}
            max_sev_weight = max(severity_weights.get(s, 0) for s in meta["severities"])
            
            # Fleet consensus bonus: appears in multiple independent feeds
            consensus_score = max_sev_weight + min(feed_count - 1, 3)
            
            consensus[ip] = {
                "feeds": list(set(meta["feeds"])),
                "feed_count": feed_count,
                "max_severity": max(meta["severities"], key=lambda s: severity_weights.get(s, 0)),
                "consensus_score": consensus_score,
                "first_seen": meta["first_seen"],
                "last_seen": meta["last_seen"],
                "sources": meta["sources"]
            }
        
        # Store in SQLite
        with sqlite3.connect(self.db_path) as conn:
            now = datetime.now(timezone.utc).isoformat()
            for ip, data in consensus.items():
                conn.execute("""
                    INSERT INTO threat_ips (ip, feeds, severities, first_seen, last_seen, source_details)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(ip) DO UPDATE SET
                        feeds=excluded.feeds,
                        severities=excluded.severities,
                        last_seen=excluded.last_seen,
                        source_details=excluded.source_details
                """, (
                    ip,
                    json.dumps(data["feeds"]),
                    json.dumps([data["max_severity"]]),
                    data["first_seen"],
                    data["last_seen"],
                    json.dumps(data["sources"])
                ))
        
        # Include enough consensus entries that newly ingested indicators are
        # visible, not just the long-lived multi-feed top 1000.
        export_limit = int(os.environ.get("THREAT_INTEL_EXPORT_LIMIT", "5000"))
        top_consensus = dict(sorted(
            consensus.items(),
            key=lambda item: item[1]["consensus_score"],
            reverse=True
        )[:export_limit])
        export = {
            "generated_at": now,
            "total_ips": len(consensus),
            "by_feed": {name: len(intel.ips) for name, intel in results.items()},
            "feed_metadata": {
                name: {
                    "description": FEEDS.get(name, {}).get("description", ""),
                    "severity": intel.severity,
                    "license": intel.license,
                    "category": intel.category,
                    "url": intel.source_url
                }
                for name, intel in results.items()
            },
            "consensus": top_consensus
        }
        
        export_path = self.data_dir / "threat_intel.json"
        with open(export_path, "w") as f:
            json.dump(export, f, separators=(",", ":"))
        
        return export

def load_previous_export(data_dir: Path) -> Dict:
    try:
        with open(data_dir / "threat_intel.json", encoding="utf-8") as f:
            previous = json.load(f)
        return previous if isinstance(previous, dict) else {}
    except (OSError, ValueError):
        return {}


def results_from_previous(previous: Dict, names: List[str]) -> Dict[str, ThreatIntel]:
    results = {}
    consensus = previous.get("consensus", {})
    if not isinstance(consensus, dict):
        return results
    fetched_at = previous.get("generated_at", datetime.now(timezone.utc).isoformat())
    for name in names:
        if name not in FEEDS:
            continue
        ips = {ip for ip, meta in consensus.items()
               if isinstance(meta, dict) and name in (meta.get("feeds") or [])}
        if not ips:
            continue
        results[name] = ThreatIntel(
            feed_name=name,
            ips=ips,
            severity=FEEDS[name]["severity"],
            fetched_at=fetched_at,
            source_url=FEEDS[name]["url"],
            license=FEEDS[name].get("license", ""),
            category=FEEDS[name].get("category", "")
        )
    return results


async def run_ingestion(data_dir: str = "./data") -> Dict:
    """Main entry point for GitHub Actions workflow."""
    data_path = Path(data_dir)
    previous = load_previous_export(data_path)
    ingestor = ThreatFeedIngestor(data_path)
    results = await ingestor.fetch_all()
    for name, intel in results_from_previous(previous, [n for n in FEEDS if n not in results]).items():
        results[name] = intel
    if not results:
        return previous or {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_ips": 0,
            "by_feed": {},
            "consensus": {}
        }
    return ingestor.merge_and_store(results)

if __name__ == "__main__":
    import asyncio
    asyncio.run(run_ingestion())