"""Gunicorn configuration for production deployment."""

bind = "0.0.0.0:8000"
workers = 4
worker_class = "uvicorn.workers.UvicornWorker"
timeout = 120
keepalive = 5
accesslog = "-"
errorlog = "-"
loglevel = "info"
limit_request_body = 10 * 1024 * 1024  # 10 MB
