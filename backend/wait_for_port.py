"""Used by start.bat: wait until host:port accepts connections (exit 1 on timeout)."""
import socket
import sys
import time

host, port, timeout = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 60
deadline = time.time() + timeout
while time.time() < deadline:
    try:
        socket.create_connection((host, port), timeout=1).close()
        sys.exit(0)
    except OSError:
        time.sleep(1)
sys.exit(1)
