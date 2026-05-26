#!/bin/bash
set -e

echo "Waiting for PostgreSQL..."
python << END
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
python manage.py migrate --noinput

echo "Checking technique data..."
if [ "${LOAD_DATA_ON_STARTUP:-false}" = "true" ]; then
    echo "Loading technique data (LOAD_DATA_ON_STARTUP=true)..."
    python manage.py update_techniques --type all --load
else
    echo "Skipping data load (LOAD_DATA_ON_STARTUP=false)."
    echo "To load manually: docker-compose run --rm web python manage.py update_techniques --type all --load"
fi

echo "Collecting static files..."
python manage.py collectstatic --noinput --clear

echo "Starting Gunicorn..."
exec gunicorn naruto_techniques.wsgi:application \
  --config /app/gunicorn.conf.py
