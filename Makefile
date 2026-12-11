.PHONY: all init validate blocklist osint kenya test

all: help

help:
	@echo "Bulwark Static Site - Makefile"
	@echo ""
	@echo "Available commands:"
	@echo "  init         Set up local environment (create .env from template)"
	@echo "  validate     Run configuration validation"
	@echo "  blocklist    Build public blocklist snapshot"
	@echo "  osint        Build OSINT sources snapshot"
	@echo "  kenya        Build Kenya incidents snapshot"
	@echo "  check        Verify data freshness"
	@echo "  test         Run simple tests (if available)"

init:
	@if [ ! -f .env ]; then \
		echo "Creating .env from template..."; \
		cat > .env << 'EOF'
# Bulwark Environment Variables
# Copy this file and fill in your values
ABUSECH_AUTH_KEY=your_abusech_key_here
OTX_API_KEY=your_otx_key_here
ACLED_KEY=your_acled_key_here
ACLED_EMAIL=oromidaniell@gmail.com
EOF
		echo ".env created - please edit with your actual keys"
	else
		echo ".env already exists"
	fi

validate:
	python scripts/validate-config.py

blocklist:
	python scripts/build-blocklist.py

osint:
	python scripts/build-osint.py

kenya:
	python scripts/build-kenya-incidents.py

check:
	python - <<'PY'
	import json
	from datetime import datetime, timezone, timedelta
	max_age_hours = 6
	cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
	files = ["data/blocklist.json", "data/osint_sources.json"]
	for f in files:
		try:
			with open(f, encoding="utf-8") as fh:
				data = json.load(fh)
			generated = datetime.fromisoformat(data.get("generatedUtc", "").replace("Z", "+00:00"))
			if generated < cutoff:
				print(f"FAIL {f}: data older than {max_age_hours} hours")
				exit(1)
			else:
				print(f"OK {f}: data fresh")
		except Exception as e:
			print(f"WARN {f}: {e}")
	PY