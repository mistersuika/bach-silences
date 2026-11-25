"""Local viewer: browse the bundled chorales, each drawn by its silences.

Read-only. There are no forms and no state other than a small in-memory cache
of rendered images. Nothing is written to disk and nothing is logged.
"""

from __future__ import annotations

import re
import sys
import threading
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, pages
from .corpus import bundled, bundled_names, label_for
from .pngutil import encode_png
from .sheets import notes_and_silences, plate
from .silence import summarize

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8771
MAX_PATH = 32
CACHE_SIZE = 24

CSP = (
    "default-src 'none'; style-src 'self'; img-src data:; form-action 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), interest-cohort=()",
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}
_CHORALE_PATH = re.compile(r"^/c/([1-9][0-9]{0,2})(/notes)?$")


def route(path: str, count: int) -> tuple[str, int] | None:
    """Map a request path to a view and a chorale number, or None if it is not a known page."""
    if path == "/":
        return ("plate", 1)
    if path == "/style.css":
        return ("style", 0)
    m = _CHORALE_PATH.match(path)
    if not m:
        return None
    n = int(m.group(1))
    if not 1 <= n <= count:
        return None
    return ("notes" if m.group(2) else "plate", n)


class Gallery:
    """Renders plates on request and keeps the most recent ones in memory."""

    def __init__(self, size: int = 860) -> None:
        self.size = size
        self.labels = [label_for(n) for n in bundled_names()]
        self._cache: OrderedDict[tuple[str, int], tuple[bytes, tuple[int, int]]] = OrderedDict()
        self._lock = threading.Lock()

    def image(self, kind: str, index: int) -> tuple[bytes, tuple[int, int]]:
        key = (kind, index)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            chorale = bundled(index)
            if kind == "plate":
                canvas = plate(chorale, self.size)
            else:
                canvas = notes_and_silences(chorale, self.size * 9 // 16)
            entry = (encode_png(canvas.width, canvas.height, canvas.pixels), (canvas.width, canvas.height))
            self._cache[key] = entry
            while len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
            return entry

    def plate_page(self, index: int) -> bytes:
        chorale = bundled(index)
        s = summarize(chorale)
        figures = {"rests": s.rests, "breaths": s.breaths, "share": s.silent_share * 100}
        png, size = self.image("plate", index)
        return pages.chorale_page(index, self.labels, chorale.title, figures, png, size)

    def notes_page(self, index: int) -> bytes:
        png, size = self.image("notes", index)
        return pages.notes_page(index, self.labels[index - 1], png, size)


def make_handler(gallery: Gallery, allowed_hosts: frozenset[str]):
    count = len(gallery.labels)

    class Handler(BaseHTTPRequestHandler):
        server_version = "BachSilences"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def version_string(self) -> str:
            return self.server_version

        def log_message(self, format: str, *args) -> None:
            # Deliberately silent: no addresses, paths or times are logged.
            return

        def log_error(self, format: str, *args) -> None:
            return

        def _send(self, status: HTTPStatus, body: bytes, content_type: str = "text/html; charset=utf-8",
                  head: bool = False) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for name, value in SECURITY_HEADERS.items():
                self.send_header(name, value)
            if status == HTTPStatus.METHOD_NOT_ALLOWED:
                self.send_header("Allow", "GET, HEAD")
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def _plain(self, status: HTTPStatus, head: bool = False) -> None:
            self._send(status, f"{status.value} {status.phrase}\n".encode("ascii"), "text/plain; charset=utf-8", head)

        def _host_ok(self) -> bool:
            # Refuses foreign Host headers, which also blocks DNS rebinding.
            return self.headers.get("Host", "") in allowed_hosts

        def _origin_ok(self) -> bool:
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + self.headers.get("Host", ""):
                return False
            site = self.headers.get("Sec-Fetch-Site")
            return site is None or site in ("same-origin", "none")

        def _get(self, head: bool) -> None:
            if not self._host_ok():
                self._plain(HTTPStatus.BAD_REQUEST, head)
                return
            if not self._origin_ok():
                self._plain(HTTPStatus.FORBIDDEN, head)
                return
            path = self.path
            if len(path) > MAX_PATH or "?" in path or "#" in path:
                self._plain(HTTPStatus.NOT_FOUND, head)
                return
            found = route(path, count)
            if found is None:
                self._plain(HTTPStatus.NOT_FOUND, head)
                return
            kind, index = found
            if kind == "style":
                self._send(HTTPStatus.OK, pages.STYLE.encode("utf-8"), "text/css; charset=utf-8", head)
            elif kind == "plate":
                self._send(HTTPStatus.OK, gallery.plate_page(index), head=head)
            else:
                self._send(HTTPStatus.OK, gallery.notes_page(index), head=head)

        def do_GET(self) -> None:
            self._get(head=False)

        def do_HEAD(self) -> None:
            self._get(head=True)

        def _not_allowed(self) -> None:
            self.close_connection = True
            self._plain(HTTPStatus.METHOD_NOT_ALLOWED)

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_TRACE = do_CONNECT = _not_allowed

    return Handler


def allowed_hosts_for(host: str, port: int) -> frozenset[str]:
    names = {host, "127.0.0.1", "localhost"}
    hosts = {f"{name}:{port}" for name in names}
    hosts.add(f"[::1]:{port}")
    return frozenset(hosts)


def build_server(host: str, port: int, gallery: Gallery | None = None) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), BaseHTTPRequestHandler)
    httpd.daemon_threads = True
    actual = httpd.server_address[1]
    httpd.RequestHandlerClass = make_handler(gallery or Gallery(), allowed_hosts_for(host, actual))
    return httpd


def serve(host: str, port: int) -> None:
    if host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Warning: binding to {host} exposes the viewer beyond this machine.", file=sys.stderr)
    httpd = build_server(host, port)
    shown = f"[{host}]" if ":" in host else host
    print(f"Bach Silences {__version__} is open at http://{shown}:{httpd.server_address[1]}/  (Ctrl+C to stop)",
          flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
