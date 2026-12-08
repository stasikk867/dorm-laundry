"""Bookings: the operation of UC2 Book Machine and the life cycle of a booking.

The state machine of docs/3-behavior lives in ONE place: TRANSITIONS, IGNORED and next_state() below.
This file knows nothing about HTTP; api.py translates.
"""
import sqlite3
from datetime import datetime, time, timedelta

SLOT = timedelta(hours=2)               # BR-1
CHECK_IN_LIMIT = timedelta(minutes=15)  # BR-4
MAX_ACTIVE_BOOKINGS = 2                 # BR-3


class NotAllowed(Exception):
    """A business rule says no. Carries the reason and, if useful, details to show to the resident."""

    def __init__(self, reason, **details):
        super().__init__(reason)
        self.details = details


class NotFound(Exception):
    """No such resident, machine or booking."""


class BadRequest(Exception):
    """The request makes no sense: for example, 10:30 is not the start of a slot."""


# --- The state machine of Booking: (state, event) -> next state ------------------------------------
TRANSITIONS = {
    ("Booked", "checkIn"):      "InUse",      # guard: [slot has started], checked in change()
    ("Booked", "cancel"):       "Cancelled",  # guard: [slot has not started], checked in change()
    ("Booked", "closeMachine"): "Cancelled",
    ("Booked", "miss"):         "Missed",     # the time event at(startsAt + 15 min)
    ("InUse", "finish"):        "Completed",
    ("InUse", "endSlot"):       "Completed",  # the time event at(endsAt), finding F1
    ("InUse", "closeMachine"):  "Cancelled",  # finding F2
}
# The "ignore" cells of the state-event table: the event is harmless and changes nothing.
IGNORED = {("InUse", "miss")} | {
    (state, event) for state in ("Completed", "Cancelled", "Missed") for event in ("closeMachine", "miss", "endSlot")}


def next_state(state, event):
    """The only place that decides whether an event is allowed in a state."""
    if (state, event) in IGNORED:
        return state
    if (state, event) not in TRANSITIONS:
        raise NotAllowed(f"'{event}' is not allowed when the booking is {state}")
    return TRANSITIONS[(state, event)]
# ---------------------------------------------------------------------------------------------------


def to_text(moment):
    return moment.isoformat(timespec="minutes")


def as_booking(row):
    """A row of the table bookings with the attribute names of the class diagram."""
    ends_at = datetime.fromisoformat(row["starts_at"]) + SLOT     # /endsAt is derived, not stored
    return {"id": row["id"], "residentId": row["resident_id"], "machineId": row["machine_id"],
            "startsAt": row["starts_at"], "endsAt": to_text(ends_at),
            "createdAt": row["created_at"], "status": row["status"]}


def get(db, booking_id):
    row = db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    if row is None:
        raise NotFound(f"no booking {booking_id}")
    return as_booking(row)


def active_bookings(db, resident_id):
    rows = db.execute("SELECT * FROM bookings WHERE resident_id = ? AND status IN ('Booked', 'InUse')"
                      " ORDER BY starts_at", (resident_id,))
    return [as_booking(row) for row in rows]


def slots(machine, day):
    """BR-1: the starts of all slots of one day, from the opening to the closing time of the laundry room."""
    start = datetime.combine(day, time.fromisoformat(machine["opens_at"]))
    closing = datetime.combine(day, time.fromisoformat(machine["closes_at"]))
    result = []
    while start + SLOT <= closing:
        result.append(start)
        start += SLOT
    return result


def is_taken(db, machine_id, start):
    return db.execute("SELECT 1 FROM bookings WHERE machine_id = ? AND starts_at = ?"
                      " AND status IN ('Booked', 'InUse')", (machine_id, to_text(start))).fetchone() is not None


def free_slots(db, machine, day, now):
    return [to_text(start) for start in slots(machine, day)
            if start > now and not is_taken(db, machine["id"], start)]


def notify(db, recipient, text, now):
    """The Messenger Service is simulated: the message is stored in outbox and is not sent."""
    db.execute("INSERT INTO outbox (recipient, text, created_at) VALUES (?, ?, ?)", (recipient, text, to_text(now)))


def book(db, resident_id, machine_id, starts_at, now=None):
    """UC2 Book Machine, steps 4 to 7 of the main success scenario."""
    now = now or datetime.now()
    pass_time(db, now)
    resident = db.execute("SELECT * FROM residents WHERE id = ?", (resident_id,)).fetchone()
    machine = db.execute("SELECT m.*, r.opens_at, r.closes_at FROM machines m"
                         " JOIN laundry_rooms r ON r.id = m.laundry_room_id WHERE m.id = ?", (machine_id,)).fetchone()
    if resident is None or machine is None:
        raise NotFound("no such resident or machine")
    try:
        start = datetime.fromisoformat(starts_at)
    except (TypeError, ValueError):
        raise BadRequest("startsAt must look like 2030-01-15T10:00") from None
    if start not in slots(machine, start.date()):
        raise BadRequest("startsAt is not the start of a slot")

    if start <= now:                                                              # extension 4a
        raise NotAllowed("the slot has already started")
    if db.execute("SELECT 1 FROM repairs WHERE machine_id = ? AND finished_at IS NULL", (machine_id,)).fetchone():
        raise NotAllowed("the machine is under repair")                           # extension 4b
    if is_taken(db, machine_id, start):                                           # extension 4c
        raise NotAllowed("the slot is already taken", freeSlots=free_slots(db, machine, start.date(), now))
    active = active_bookings(db, resident_id)
    if len(active) >= MAX_ACTIVE_BOOKINGS:                                        # extension 4d
        raise NotAllowed("the resident already has two active bookings", activeBookings=active)

    try:
        with db:  # one transaction: the booking and the message are stored together, or not at all
            cursor = db.execute("INSERT INTO bookings (resident_id, machine_id, starts_at, created_at, status)"
                                " VALUES (?, ?, ?, ?, 'Booked')",
                                (resident_id, machine_id, to_text(start), to_text(now)))          # step 5
            notify(db, resident["messenger_handle"],
                   f"Machine {machine['number']} is booked for {to_text(start)}", now)            # step 6
    except sqlite3.IntegrityError:  # ADR-001: somebody took the slot after our check; the unique index noticed
        raise NotAllowed("the slot is already taken",
                         freeSlots=free_slots(db, machine, start.date(), now)) from None
    return get(db, cursor.lastrowid)                                              # step 7


def change(db, booking_id, event, now=None):
    """Sends one event to a booking: the state machine decides, then the guards, then the effect."""
    now = now or datetime.now()
    with db:
        booking = get(db, booking_id)
        new_status = next_state(booking["status"], event)
        if new_status == booking["status"]:                       # an "ignore" cell
            return booking
        started = datetime.fromisoformat(booking["startsAt"]) <= now
        if event == "checkIn" and not started:                    # guard [slot has started]
            raise NotAllowed("the slot has not started yet")
        if event == "cancel" and started:                         # guard [slot has not started]
            raise NotAllowed("the slot has already started")
        db.execute("UPDATE bookings SET status = ? WHERE id = ?", (new_status, booking_id))
        if event in ("closeMachine", "miss"):                     # effect: notify resident
            handle = db.execute("SELECT messenger_handle FROM residents WHERE id = ?",
                                (booking["residentId"],)).fetchone()[0]
            notify(db, handle, f"Your booking for {booking['startsAt']} is now {new_status}", now)
    return get(db, booking_id)


def pass_time(db, now):
    """The two time events. They fire for every booking whose moment has come."""
    for row in db.execute("SELECT id, starts_at, status FROM bookings WHERE status IN ('Booked', 'InUse')").fetchall():
        start = datetime.fromisoformat(row["starts_at"])
        if row["status"] == "Booked" and now >= start + CHECK_IN_LIMIT:
            change(db, row["id"], "miss", now)
        elif row["status"] == "InUse" and now >= start + SLOT:
            change(db, row["id"], "endSlot", now)
