"""The Database container of DormLaundry: one SQLite file.

The tables are the ERD of docs/2-structure: same names, same keys.
All times are local times of the dormitory, stored as text: '2030-01-15T10:00'.
"""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS residents (
  id               INTEGER PRIMARY KEY,
  name             TEXT NOT NULL,
  messenger_handle TEXT NOT NULL UNIQUE,
  room_number      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS managers (
  id               INTEGER PRIMARY KEY,
  name             TEXT NOT NULL,
  messenger_handle TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS laundry_rooms (
  id         INTEGER PRIMARY KEY,
  manager_id INTEGER NOT NULL REFERENCES managers (id),            -- exactly 1 manager
  name       TEXT NOT NULL UNIQUE,
  opens_at   TEXT NOT NULL,
  closes_at  TEXT NOT NULL,
  CHECK (opens_at < closes_at)
);
CREATE TABLE IF NOT EXISTS machines (
  id              INTEGER PRIMARY KEY,
  laundry_room_id INTEGER NOT NULL REFERENCES laundry_rooms (id),  -- exactly 1 laundry room
  number          INTEGER NOT NULL,
  UNIQUE (laundry_room_id, number)                                 -- no two machines with one number in a room
);
CREATE TABLE IF NOT EXISTS repairs (
  id          INTEGER PRIMARY KEY,
  machine_id  INTEGER NOT NULL REFERENCES machines (id),           -- exactly 1 machine
  reason      TEXT NOT NULL,
  started_at  TEXT NOT NULL,
  finished_at TEXT                                                 -- empty while the repair goes on
);
CREATE TABLE IF NOT EXISTS bookings (
  id          INTEGER PRIMARY KEY,
  resident_id INTEGER NOT NULL REFERENCES residents (id),          -- exactly 1 resident
  machine_id  INTEGER NOT NULL REFERENCES machines (id),           -- exactly 1 machine
  starts_at   TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  status      TEXT NOT NULL CHECK (status IN ('Booked', 'InUse', 'Completed', 'Cancelled', 'Missed'))
);
-- BR-2 and ADR-001: a machine has at most one active booking (Booked or InUse) for a slot
CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking_per_slot
  ON bookings (machine_id, starts_at) WHERE status IN ('Booked', 'InUse');
CREATE TABLE IF NOT EXISTS outbox (                                -- messages waiting to be sent (UC2, extension 6a)
  id         INTEGER PRIMARY KEY,
  recipient  TEXT NOT NULL,
  text       TEXT NOT NULL,
  created_at TEXT NOT NULL,
  sent_at    TEXT
);
"""

DEMO_DATA = """
INSERT INTO managers (id, name, messenger_handle) VALUES (1, 'Halyna Demo', '@halyna_demo');
INSERT INTO laundry_rooms (id, manager_id, name, opens_at, closes_at) VALUES
  (1, 1, 'Ground floor', '08:00', '22:00');
INSERT INTO machines (id, laundry_room_id, number) VALUES (1, 1, 1), (2, 1, 2), (3, 1, 3);
INSERT INTO repairs (id, machine_id, reason, started_at) VALUES (1, 3, 'The door does not lock', '2026-12-01T09:00');
INSERT INTO residents (id, name, messenger_handle, room_number) VALUES
  (1, 'Ivan Demo',  '@ivan_demo',  '214'),
  (2, 'Sofia Demo', '@sofia_demo', '305'),
  (3, 'Petro Demo', '@petro_demo', '118');
"""


def connect(path="dormlaundry.db", demo_data=False):
    """Opens the database, creates the missing tables and, if asked, fills an empty database with demo data."""
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")      # SQLite checks foreign keys only when told to
    db.executescript(SCHEMA)
    if demo_data and db.execute("SELECT COUNT(*) FROM machines").fetchone()[0] == 0:
        db.executescript(DEMO_DATA)
    return db
