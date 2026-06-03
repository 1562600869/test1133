import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import db

PORT = 7483
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length:
            return json.loads(self.rfile.read(length))
        return {}

    def _serve_static(self, path):
        if path == "/" or path == "":
            path = "/index.html"
        filepath = os.path.join(STATIC_DIR, path.lstrip("/"))
        if not os.path.isfile(filepath):
            self.send_error(404)
            return
        ext = os.path.splitext(filepath)[1]
        ct = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".png": "image/png",
            ".ico": "image/x-icon",
        }.get(ext, "application/octet-stream")
        with open(filepath, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        if path.startswith("/api/"):
            self._handle_api_get(path, qs)
        else:
            self._serve_static(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path.startswith("/api/"):
            self._handle_api_post(path)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path.startswith("/api/"):
            self._handle_api_put(path)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path.startswith("/api/"):
            self._handle_api_delete(path)

    def _handle_api_get(self, path, qs):
        if path == "/api/members":
            self._send_json(db.member_list())
        elif path == "/api/routes":
            self._send_json(db.route_list())
        elif path == "/api/ascents":
            self._send_json(db.ascent_list())
        elif path == "/api/stats/route":
            rid = qs.get("route_id", [None])[0]
            if rid is None:
                self._send_json({"error": "route_id required"}, 400)
            else:
                self._send_json(db.stats_route(int(rid)))
        elif path == "/api/stats/member":
            mid = qs.get("member_id", [None])[0]
            if mid is None:
                self._send_json({"error": "member_id required"}, 400)
            else:
                self._send_json(db.stats_member(int(mid)))
        elif path == "/api/stats/monthly":
            self._send_json(db.stats_monthly())
        else:
            self._send_json({"error": "not found"}, 404)

    def _handle_api_post(self, path):
        data = self._read_body()
        try:
            if path == "/api/members":
                oid = db.member_create(data)
                self._send_json({"id": oid}, 201)
            elif path == "/api/routes":
                oid = db.route_create(data)
                self._send_json({"id": oid}, 201)
            elif path == "/api/ascents":
                oid = db.ascent_create(data)
                self._send_json({"id": oid}, 201)
            else:
                self._send_json({"error": "not found"}, 404)
        except db.ValidationError as e:
            self._send_json({"error": str(e)}, 400)
        except Exception as e:
            self._send_json({"error": str(e)}, 400)

    def _handle_api_put(self, path):
        data = self._read_body()
        try:
            if path.startswith("/api/members/"):
                mid = int(path.split("/")[-1])
                db.member_update(mid, data)
                self._send_json({"ok": True})
            elif path.startswith("/api/routes/"):
                rid = int(path.split("/")[-1])
                db.route_update(rid, data)
                self._send_json({"ok": True})
            else:
                self._send_json({"error": "not found"}, 404)
        except db.ValidationError as e:
            self._send_json({"error": str(e)}, 400)
        except Exception as e:
            self._send_json({"error": str(e)}, 400)

    def _handle_api_delete(self, path):
        try:
            if path.startswith("/api/members/"):
                mid = int(path.split("/")[-1])
                db.member_delete(mid)
                self._send_json({"ok": True})
            elif path.startswith("/api/routes/"):
                rid = int(path.split("/")[-1])
                db.route_delete(rid)
                self._send_json({"ok": True})
            elif path.startswith("/api/ascents/"):
                aid = int(path.split("/")[-1])
                db.ascent_delete(aid)
                self._send_json({"ok": True})
            else:
                self._send_json({"error": "not found"}, 404)
        except Exception as e:
            self._send_json({"error": str(e)}, 400)


def main():
    db.init_db()
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Climbing Gym Manager running at http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
