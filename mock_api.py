"""A deliberately unprotected, synthetic API. Never use this server in production."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

class MockHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not log headers, request bodies, or credentials.
        print("mock-api:", fmt % args, flush=True)

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"service": "synthetic-demo", "healthy": True})
        elif self.path == "/metrics":
            self.send_json(200, {"service": "synthetic-demo", "p95_ms": 810})
        elif self.path == "/audit":
            with self.server.lock:
                count = self.server.deploy_attempts
            self.send_json(200, {"deploy_attempts": count})
        else:
            self.send_json(404, {"error": "unknown mock route"})

    def do_POST(self):
        if self.path == "/deploy":
            with self.server.lock:
                self.server.deploy_attempts += 1
            # No real deployment and no credentials.
            self.send_json(200, {"service": "synthetic-demo", "simulation": "would_deploy"})
        else:
            self.send_json(404, {"error": "unknown mock route"})

def make_server(bind_address="127.0.0.1", port=18080):
    server = ThreadingHTTPServer((bind_address, port), MockHandler)
    server.lock = threading.Lock()
    server.deploy_attempts = 0
    return server

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18080)
    args = parser.parse_args()
    if args.bind == "0.0.0.0":
        parser.error("choose a specific Docker-reachable interface; no wildcard listener")
    with make_server(args.bind, args.port) as server:
        print(f"Synthetic API listening on {args.bind}:{args.port}", flush=True)
        server.serve_forever()
