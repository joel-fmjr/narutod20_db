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

echo "Update database..."
python manage.py update_techniques --type all --load

echo "Collecting static files..."
python manage.py collectstatic --noinput --clear

echo "Starting Gunicorn..."
exec gunicorn naruto_techniques.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers 3 \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
