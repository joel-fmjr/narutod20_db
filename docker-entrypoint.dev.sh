#!/bin/bash
# Development entrypoint script - simplified for fast iteration
set -e

echo "Waiting for PostgreSQL..."
uv run python << END
import socket
import time
import os

host = os.environ.get('POSTGRES_HOST', 'db')
port = int(os.environ.get('POSTGRES_PORT', '5432'))

while True:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        sock.connect((host, port))
        sock.close()
        break
    except socket.error:
        time.sleep(0.1)
END
echo "PostgreSQL started"

echo "Running migrations..."
uv run python manage.py migrate --noinput

# Optional data loading based on environment variable
if [ "${LOAD_DATA_ON_STARTUP:-false}" = "true" ]; then
    echo "Loading technique data..."
    uv run python manage.py update_techniques --type all --load
else
    echo "Skipping data load (set LOAD_DATA_ON_STARTUP=true to enable)"
    echo "To load data manually: docker-compose -f docker-compose.dev.yml exec web python manage.py update_techniques --type all --load"
fi

echo ""
echo "=========================================="
echo "Starting Django development server..."
echo "Application will be available at http://localhost:8000"
echo "Code changes will automatically reload the server"
echo "Press Ctrl+C to stop"
echo "=========================================="
echo ""

# CRITICAL: Use exec for proper signal handling (Ctrl+C works correctly)
exec uv run python manage.py runserver 0.0.0.0:8000
