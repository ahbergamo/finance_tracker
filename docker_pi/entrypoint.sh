#!/bin/sh
set -e

# The database lives on another machine (e.g. a NAS), which may boot after the Pi.
echo "Waiting for database at $DB_HOST:$DB_PORT..."
python - <<'PY'
import os
import socket
import sys
import time

address = (os.environ["DB_HOST"], int(os.environ.get("DB_PORT", "3306")))
for _ in range(60):
    try:
        socket.create_connection(address, timeout=2).close()
        sys.exit(0)
    except OSError:
        time.sleep(2)
sys.exit("Database not reachable, giving up (Docker will restart the container).")
PY

flask db upgrade

# The access log is gunicorn's standard format plus how long each request took, in milliseconds.
exec gunicorn -b 0.0.0.0:5000 --timeout 120 --workers 2 --threads 4 --access-logfile - \
    --access-logformat '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(M)sms' \
    run:app
