#!/usr/bin/env python3
"""Validate Bulwark configuration and data files."""
import json
import os
import sys
from pathlib import Path

# Resolve paths relative to the project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]  # Bulwark root
DATA_DIR = PROJECT_ROOT / "data"


def check_env_var(name: str, required: bool = True) -> bool:
    """Check if an environment variable is set."""
    value = os.environ.get(name, "").strip()
    if required and not value:
        print(f"FAIL: {name} environment variable not configured")
        return False
    if value and name in ("ABUSECH_AUTH_KEY", "OTX_API_KEY", "ACLED_KEY", "ACLED_EMAIL"):
        print(f"OK: {name} is configured")
        return True
    if not required:
        print(f"OK: {name} not configured (optional)")
    return True


def check_data_files() -> list:
    """Check that required data files exist and are valid."""
    errors = []
    
    # Check blocklist.json
    blocklist_path = DATA_DIR / "blocklist.json"
    if blocklist_path.exists():
        try:
            with open(blocklist_path, encoding="utf-8") as f:
                data = json.load(f)
            if "generatedUtc" not in data:
                errors.append("blocklist.json: missing generatedUtc")
            if "sources" not in data:
                errors.append("blocklist.json: missing sources")
            if "nets" not in data:
                errors.append("blocklist.json: missing nets")
            if "domains" not in data:
                errors.append("blocklist.json: missing domains")
            else:
                print(f"OK: blocklist.json valid (generated: {data.get('generatedUtc')})")
        except (json.JSONDecodeError, OSError) as e:
            errors.append(f"blocklist.json: invalid JSON - {e}")
    else:
        errors.append("blocklist.json: file not found")
    
    # Check osint_sources.json
    osint_path = DATA_DIR / "osint_sources.json"
    if osint_path.exists():
        try:
            with open(osint_path, encoding="utf-8") as f:
                data = json.load(f)
            if "generatedUtc" not in data:
                errors.append("osint_sources.json: missing generatedUtc")
            else:
                print(f"OK: osint_sources.json valid (generated: {data.get('generatedUtc')})")
        except (json.JSONDecodeError, OSError) as e:
            errors.append(f"osint_sources.json: invalid JSON - {e}")
    else:
        errors.append("osint_sources.json: file not found")
    
    # Check kenya_incidents.json
    kenya_path = DATA_DIR / "kenya_incidents.json"
    if kenya_path.exists():
        try:
            with open(kenya_path, encoding="utf-8") as f:
                data = json.load(f)
            if "generatedUtc" not in data:
                errors.append("kenya_incidents.json: missing generatedUtc")
            else:
                print(f"OK: kenya_incidents.json valid (generated: {data.get('generatedUtc')})")
        except (json.JSONDecodeError, OSError) as e:
            errors.append(f"kenya_incidents.json: invalid JSON - {e}")
    else:
        errors.append("kenya_incidents.json: file not found")
    
    return errors


def check_directories() -> list:
    """Check that required directories exist and are writable."""
    errors = []
    
    dirs = [DATA_DIR, PROJECT_ROOT / "scripts"]
    for d in dirs:
        if d.exists() and os.access(d, os.W_OK):
            print(f"OK: {d} exists and is writable")
        elif not d.exists():
            errors.append(f"{d} does not exist")
        else:
            errors.append(f"{d} exists but is not writable")
    
    return errors


def main() -> int:
    """Run all validation checks."""
    print("=== Bulwark Configuration Validation ===\n")
    
    all_ok = True
    
    # Check environment variables
    print("--- Environment Variables ---")
    for var in ["ABUSECH_AUTH_KEY", "OTX_API_KEY", "ACLED_KEY", "ACLED_EMAIL"]:
        if not check_env_var(var, required=False):
            all_ok = False
    
    # Check data files
    print("\n--- Data Files ---")
    file_errors = check_data_files()
    if file_errors:
        for err in file_errors:
            print(f"FAIL: {err}")
        all_ok = False
    
    # Check directories
    print("\n--- Directories ---")
    dir_errors = check_directories()
    if dir_errors:
        for err in dir_errors:
            print(f"FAIL: {err}")
        all_ok = False
    
    # Summary
    print("\n=== Summary ===")
    if all_ok:
        print("All checks passed!")
        return 0
    else:
        print("Some checks failed. See above for details.")
        return 1


if __name__ == "__main__":
    sys.exit(main())