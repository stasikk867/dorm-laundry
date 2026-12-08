"""The API container of DormLaundry.

Run:   python3 src/api.py
POST /bookings is the message of the sequence diagram in docs/3-behavior (UC2 Book Machine).
GET /bookings/{id} only reads; it shows that a booking is still there after a restart.
"""
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

import bookings
import db as database


class Api(BaseHTTPRequestHandler):
    db = None  # set by serve()

    def do_GET(self):
        match = re.fullmatch(r"/bookings/(\d+)", self.path)
        if match:
            return self.run(200, bookings.get, int(match[1]))
        self.answer(404, {"error": "no such address"})

    def do_POST(self):
        if self.path != "/bookings":
            return self.answer(404, {"error": "no such address"})
        body = self.read_json()
        if not isinstance(body, dict) or type(body.get("residentId")) is not int \
                or type(body.get("machineId")) is not int or "startsAt" not in body:
            return self.answer(400, {"error": "residentId (number), machineId (number) and startsAt are required"})
        self.run(201, bookings.book, body["residentId"], body["machineId"], body["startsAt"])

    def run(self, success_status, operation, *arguments):
        """Calls a business operation and turns its result, or its refusal, into an HTTP answer."""
        try:
            self.answer(success_status, operation(self.db, *arguments))
        except bookings.NotAllowed as refusal:
            self.answer(409, {"error": str(refusal), **refusal.details})
        except bookings.NotFound as missing:
            self.answer(404, {"error": str(missing)})
        except bookings.BadRequest as mistake:
            self.answer(400, {"error": str(mistake)})

    def read_json(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except ValueError:
            return None

    def answer(self, status, body):
        data = json.dumps(body, ensure_ascii=False, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep the console quiet
        pass


def serve(db, port=8000):
    Api.db = db
    return HTTPServer(("127.0.0.1", port), Api)


if __name__ == "__main__":
    server = serve(database.connect("dormlaundry.db", demo_data=True))
    print("DormLaundry API: http://localhost:8000   (stop with Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
