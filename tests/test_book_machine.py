"""UC2 Book Machine: the main success scenario through the real API, and every extension of step 4.

Run:   python3 -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import api  # noqa: E402
import bookings  # noqa: E402
import db as database  # noqa: E402

NOW = datetime.fromisoformat("2030-01-15T09:00")


class ThroughTheApi(unittest.TestCase):
    def start(self, file):
        """Starts the API in its own thread, with its own database connection. Returns a function that stops it."""
        server = api.serve(None, port=0)                        # port 0: any free port
        self.address = f"http://127.0.0.1:{server.server_port}"
        ready = threading.Event()

        def run():
            api.Api.db = database.connect(file, demo_data=True)
            ready.set()
            server.serve_forever(poll_interval=0.05)
            api.Api.db.close()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        ready.wait()

        def stop():
            server.shutdown()
            thread.join()
            server.server_close()
        return stop

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.address + path, data=data, method=method)
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_book_refuse_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            file = str(Path(folder) / "test.db")
            stop = self.start(file)
            try:
                wish = {"residentId": 1, "machineId": 1, "startsAt": "2030-01-15T10:00"}
                status, booking = self.call("POST", "/bookings", wish)
                self.assertEqual((status, booking["status"], booking["endsAt"]), (201, "Booked", "2030-01-15T12:00"))
                status, refusal = self.call("POST", "/bookings", {**wish, "residentId": 2})
                self.assertEqual((status, refusal["error"]), (409, "the slot is already taken"))
                self.assertEqual(self.call("POST", "/bookings", {"residentId": 1})[0], 400)
                self.assertEqual(self.call("POST", "/bookings", {**wish, "machineId": 99})[0], 404)
            finally:
                stop()
            stop = self.start(file)                             # the same file after a restart
            try:
                self.assertEqual(self.call("GET", f"/bookings/{booking['id']}"), (200, booking))
            finally:
                stop()


class StepFour(unittest.TestCase):
    def setUp(self):
        self.db = database.connect(":memory:", demo_data=True)
        self.addCleanup(self.db.close)

    def book(self, resident, machine, clock):
        return bookings.book(self.db, resident, machine, f"2030-01-15T{clock}", now=NOW)

    def count(self, table):
        return self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def refused(self, resident, machine, clock, reason):
        """The booking is refused with this reason, and nothing is stored."""
        before = self.count("bookings"), self.count("outbox")
        with self.assertRaises(bookings.NotAllowed) as caught:
            self.book(resident, machine, clock)
        self.assertEqual(str(caught.exception), reason)
        self.assertEqual((self.count("bookings"), self.count("outbox")), before)
        return caught.exception.details

    def test_confirmation_is_stored_with_the_booking(self):     # steps 5 and 6
        self.book(1, 1, "10:00")
        rows = [tuple(row) for row in self.db.execute("SELECT recipient, text, sent_at FROM outbox")]
        self.assertEqual(rows, [("@ivan_demo", "Machine 1 is booked for 2030-01-15T10:00", None)])

    def test_4a_slot_has_started(self):
        self.refused(1, 1, "08:00", "the slot has already started")

    def test_4b_machine_under_repair(self):
        self.refused(1, 3, "10:00", "the machine is under repair")

    def test_4c_slot_is_taken(self):
        self.book(1, 1, "10:00")
        details = self.refused(2, 1, "10:00", "the slot is already taken")
        self.assertEqual(details["freeSlots"], [f"2030-01-15T{hour}:00" for hour in (12, 14, 16, 18, 20)])

    def test_4c_two_residents_at_the_same_moment(self):         # ADR-001: the check saw a free slot, the index did not
        self.book(1, 1, "10:00")
        with mock.patch.object(bookings, "is_taken", return_value=False):
            self.refused(2, 1, "10:00", "the slot is already taken")

    def test_4d_two_active_bookings(self):
        self.book(1, 1, "10:00")
        self.book(1, 2, "10:00")
        details = self.refused(1, 1, "12:00", "the resident already has two active bookings")
        self.assertEqual(len(details["activeBookings"]), 2)

    def test_a_cancelled_booking_frees_the_slot(self):
        booking = self.book(1, 1, "10:00")
        bookings.change(self.db, booking["id"], "cancel", NOW)
        self.assertEqual(self.book(2, 1, "10:00")["status"], "Booked")

    def test_not_a_slot(self):
        for clock in ("10:30", "09:00", "22:00", "nonsense"):
            with self.subTest(clock=clock), self.assertRaises(bookings.BadRequest):
                self.book(1, 1, clock)


if __name__ == "__main__":
    unittest.main()
