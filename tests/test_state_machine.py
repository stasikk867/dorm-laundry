"""The state machine of Booking, compared with the state-event table of docs/3-behavior.

Run:   python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import bookings  # noqa: E402
import db as database  # noqa: E402

EVENTS = ["checkIn", "cancel", "finish", "closeMachine", "miss", "endSlot"]
TABLE = {  # the state-event table, row by row; "n/a" is refused by the code, like "reject"
    "Booked":    ["InUse",  "Cancelled", "reject",    "Cancelled", "Missed", "n/a"],
    "InUse":     ["reject", "reject",    "Completed", "Cancelled", "ignore", "Completed"],
    "Completed": ["reject", "reject",    "reject",    "ignore",    "ignore", "ignore"],
    "Cancelled": ["reject", "reject",    "reject",    "ignore",    "ignore", "ignore"],
    "Missed":    ["reject", "reject",    "reject",    "ignore",    "ignore", "ignore"],
}


class StateEventTable(unittest.TestCase):
    def test_every_cell(self):
        for state, cells in TABLE.items():
            for event, cell in zip(EVENTS, cells):
                with self.subTest(state=state, event=event):
                    if cell in ("reject", "n/a"):
                        with self.assertRaises(bookings.NotAllowed):
                            bookings.next_state(state, event)
                    else:
                        expected = state if cell == "ignore" else cell
                        self.assertEqual(bookings.next_state(state, event), expected)


class LifeOfABooking(unittest.TestCase):
    """The tests TC1-TC5 of docs/3-behavior. The slot is 10:00-12:00."""

    def setUp(self):
        self.db = database.connect(":memory:", demo_data=True)
        self.addCleanup(self.db.close)
        self.id = bookings.book(self.db, 1, 1, "2030-01-15T10:00", now=self.at("09:00"))["id"]

    def at(self, clock):
        return datetime.fromisoformat(f"2030-01-15T{clock}")

    def send(self, event, clock):
        return bookings.change(self.db, self.id, event, self.at(clock))["status"]

    def status(self):
        return bookings.get(self.db, self.id)["status"]

    def test_tc1_main_path(self):
        self.assertEqual(self.send("checkIn", "10:05"), "InUse")
        self.assertEqual(self.send("finish", "11:30"), "Completed")

    def test_tc2_guards(self):
        with self.assertRaises(bookings.NotAllowed):
            self.send("checkIn", "09:59")
        with self.assertRaises(bookings.NotAllowed):
            self.send("cancel", "10:00")
        self.assertEqual(self.status(), "Booked")
        self.assertEqual(self.send("cancel", "09:59"), "Cancelled")

    def test_tc3_forgotten_finish(self):                                   # finding F1
        self.send("checkIn", "10:05")
        bookings.pass_time(self.db, self.at("11:59"))
        self.assertEqual(self.status(), "InUse")
        bookings.pass_time(self.db, self.at("12:00"))
        self.assertEqual(self.status(), "Completed")

    def test_tc4_machine_breaks_during_the_wash(self):                     # finding F2
        self.send("checkIn", "10:05")
        self.assertEqual(self.send("closeMachine", "10:40"), "Cancelled")
        last = self.db.execute("SELECT recipient, text FROM outbox ORDER BY id DESC").fetchone()
        self.assertEqual(tuple(last), ("@ivan_demo", "Your booking for 2030-01-15T10:00 is now Cancelled"))

    def test_tc5_late_resident(self):                                      # finding F3
        bookings.pass_time(self.db, self.at("10:14"))
        self.assertEqual(self.status(), "Booked")
        bookings.pass_time(self.db, self.at("10:15"))
        self.assertEqual(self.status(), "Missed")
        with self.assertRaises(bookings.NotAllowed):
            self.send("checkIn", "10:16")
        self.assertEqual(self.status(), "Missed")


if __name__ == "__main__":
    unittest.main()
