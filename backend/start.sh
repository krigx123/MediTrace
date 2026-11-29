#!/bin/sh
# Waits for the chain node, (re)creates demo data when the chain is fresh, then serves the app.
set -e
python - <<'PY'
import time, chain
for _ in range(60):
    try:
        if chain.w3().is_connected():
            break
    except Exception:
        pass
    time.sleep(2)
PY
if [ "$MEDITRACE_RESET_ON_START" = "1" ]; then
  python - <<'PY' || python manage.py reset
import sys, chain
s = chain.status()
sys.exit(0 if s.get("contract_deployed") else 1)
PY
fi
exec python app.py
