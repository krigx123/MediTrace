#!/bin/sh
# Waits for MySQL, MongoDB and the chain node, (re)creates demo data when the chain is fresh, then serves the app.
set -e
python - <<'PY'
import socket, sys, time, urllib.parse
import config, chain

def wait_port(name, host, port, timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            socket.create_connection((host, int(port)), timeout=3).close()
            print(f"{name} is up at {host}:{port}", flush=True)
            return
        except OSError:
            time.sleep(2)
    sys.exit(f"{name} did not come up at {host}:{port}")

wait_port("MySQL", config.MYSQL["host"], config.MYSQL["port"])
u = urllib.parse.urlparse(config.MONGO_URI if "://" in config.MONGO_URI else "mongodb://" + config.MONGO_URI)
wait_port("MongoDB", u.hostname or "127.0.0.1", u.port or 27017)
for _ in range(90):
    try:
        if chain.w3().is_connected():
            print("Chain node is up", flush=True)
            break
    except Exception:
        pass
    time.sleep(2)
else:
    sys.exit("Chain node did not come up at " + config.CHAIN_RPC_URL)
PY
if [ "$MEDITRACE_RESET_ON_START" = "1" ]; then
  python - <<'PY' || python manage.py reset
import sys, chain
s = chain.status()
sys.exit(0 if s.get("contract_deployed") else 1)
PY
fi
exec python app.py
