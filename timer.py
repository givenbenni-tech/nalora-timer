api/"""Vercel serverless function: returns a fresh flip-down countdown GIF on every request.

URL: https://<your-project>.vercel.app/timer.gif
Optional: ?end=2026-11-30T00:00:00-05:00  (any ISO date-time with a time zone)
"""
import datetime as dt
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flip import render_gif  # noqa: E402

# Monday 30 November 2026, 12:00 AM Eastern (Toronto) = 05:00 UTC
DEFAULT_END = "2026-11-30T00:00:00-05:00"


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        try:
            end = dt.datetime.fromisoformat(q.get("end", [DEFAULT_END])[0])
            if end.tzinfo is None:
                end = end.replace(tzinfo=dt.timezone(dt.timedelta(hours=-5)))
        except ValueError:
            end = dt.datetime.fromisoformat(DEFAULT_END)
        left = int((end - dt.datetime.now(dt.timezone.utc)).total_seconds())
        body = render_gif(max(0, left), ticks=60 if left > 0 else 0)

        self.send_response(200)
        self.send_header("Content-Type", "image/gif")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(body)
