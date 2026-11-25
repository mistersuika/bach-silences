import re
import threading
import unittest
from http.client import HTTPConnection

from bach_silences.server import DEFAULT_HOST, DEFAULT_PORT, Gallery, build_server, route


class RouteTest(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(route("/", 104), ("plate", 1))
        self.assertEqual(route("/style.css", 104), ("style", 0))
        self.assertEqual(route("/c/7", 104), ("plate", 7))
        self.assertEqual(route("/c/104/notes", 104), ("notes", 104))
        for bad in ("/c/0", "/c/105", "/c/07", "/c/1/", "/c/1/x", "/c/-1", "/c/1000", "/../etc", "/c/%31"):
            self.assertIsNone(route(bad, 104), bad)

    def test_defaults(self):
        self.assertEqual(DEFAULT_HOST, "127.0.0.1")
        self.assertEqual(DEFAULT_PORT, 8771)


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gallery = Gallery(size=220)

    def setUp(self):
        self.httpd = build_server("127.0.0.1", 0, self.gallery)
        self.port = self.httpd.server_address[1]
        self.host = f"127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            conn.close()

    def assert_security_headers(self, headers):
        csp = headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("form-action 'none'", csp)
        self.assertNotIn("script-src", csp)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertNotIn("Set-Cookie", headers)
        self.assertNotIn("Python", headers.get("Server", ""))

    def test_index(self):
        status, body, headers = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assert_security_headers(headers)
        self.assertNotIn(b"<script", body.lower())
        self.assertNotIn(b"<form", body.lower())
        self.assertIn(b"data:image/png;base64,", body)
        self.assertIn(b'href="/c/2"', body)

    def test_chorale_and_notes(self):
        status, body, headers = self.request("GET", "/c/104")
        self.assertEqual(status, 200)
        self.assertIn(b"BWV 506", body)
        status, body, headers = self.request("GET", "/c/104/notes")
        self.assertEqual(status, 200)
        self.assert_security_headers(headers)
        self.assertIn(b"data:image/png;base64,", body)

    def test_head(self):
        status, body, _ = self.request("HEAD", "/style.css")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")

    def test_stylesheet(self):
        status, _, headers = self.request("GET", "/style.css")
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("text/css"))

    def test_foreign_host_rejected(self):
        status, _, _ = self.request("GET", "/", headers={"Host": "evil.example:80"})
        self.assertEqual(status, 400)
        status, _, _ = self.request("GET", "/", headers={"Host": "evil.example"})
        self.assertEqual(status, 400)

    def test_cross_site_rejected(self):
        status, _, _ = self.request("GET", "/", headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)
        status, _, _ = self.request("GET", "/", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(status, 403)

    def test_methods_and_paths(self):
        self.assertEqual(self.request("POST", "/", b"x=1")[0], 405)
        self.assertEqual(self.request("PUT", "/")[0], 405)
        self.assertEqual(self.request("DELETE", "/")[0], 405)
        self.assertEqual(self.request("GET", "/nope")[0], 404)
        self.assertEqual(self.request("GET", "/?x=1")[0], 404)
        self.assertEqual(self.request("GET", "/c/999")[0], 404)
        self.assertEqual(self.request("GET", "/c/1" + "1" * 40)[0], 404)

    def test_pages_hold_no_outside_links(self):
        _, body, _ = self.request("GET", "/c/3")
        text = re.sub(rb'src="data:image/png;base64,[A-Za-z0-9+/=]+"', b"", body)
        self.assertNotIn(b"http://", text)
        self.assertNotIn(b"https://", text)


if __name__ == "__main__":
    unittest.main()
