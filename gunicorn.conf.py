"""
Gunicorn configuration file for naruto_techniques project.

All settings can be overridden via environment variables for easy tuning
without requiring a Docker image rebuild.

Reference: https://docs.gunicorn.org/en/stable/settings.html
"""

import multiprocessing
import os

# ---------------------------------------------------------------------------
# Binding
# ---------------------------------------------------------------------------
bind = "0.0.0.0:8000"

# ---------------------------------------------------------------------------
# Worker processes
# Gunicorn recommends (2 * CPU cores) + 1 for sync workers with I/O-bound
# workloads (DB queries, Redis). Configurable via env for VPS tuning.
# ---------------------------------------------------------------------------
workers = int(os.environ.get("GUNICORN_WORKERS", multiprocessing.cpu_count() * 2 + 1))
worker_class = "sync"
threads = int(os.environ.get("GUNICORN_THREADS", 1))

# ---------------------------------------------------------------------------
# Timeouts
# ---------------------------------------------------------------------------
# Worker timeout — kill and restart a worker that takes longer than this
timeout = int(os.environ.get("GUNICORN_TIMEOUT", 120))
# Graceful timeout — give workers this many seconds to finish on shutdown
graceful_timeout = 30
# Keep-alive — seconds to wait for next request on a keep-alive connection
keepalive = 5

# ---------------------------------------------------------------------------
# Memory leak prevention
# Workers are recycled after handling max_requests (± jitter) requests.
# This prevents gradual memory growth in long-lived processes.
# ---------------------------------------------------------------------------
max_requests = int(os.environ.get("GUNICORN_MAX_REQUESTS", 1000))
max_requests_jitter = int(os.environ.get("GUNICORN_MAX_REQUESTS_JITTER", 100))

# ---------------------------------------------------------------------------
# Logging — use "-" to log to stdout/stderr (Docker-friendly)
# ---------------------------------------------------------------------------
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOG_LEVEL", "info")
# Include response time (µs) in access log
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)sµs'

# ---------------------------------------------------------------------------
# Process naming (visible in `ps aux`)
# ---------------------------------------------------------------------------
proc_name = "naruto_techniques"
