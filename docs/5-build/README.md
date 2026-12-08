# Lab 5 — Build and check

## What was built

One vertical slice: the main use case **UC2 Book Machine**, from an API call down to the database. The life cycle of a
booking (check in, cancel, finish, close the machine, the two time events) is built in the business rules and tested, but
has no API operations yet.

| File | What it is | Model it follows |
|---|---|---|
| [src/api.py](../../src/api.py) | the API container: `POST /bookings`, `GET /bookings/{id}` | `POST /bookings` is the message of the [sequence diagram](../3-behavior/README.md) |
| [src/bookings.py](../../src/bookings.py) | the business rules and the state machine | the [specification of UC2](../1-requirements/README.md), the [state machine and its table](../3-behavior/README.md) |
| [src/db.py](../../src/db.py) | the Database container: the tables and the demo data | the [ERD](../2-structure/README.md) |
| [tests/test_book_machine.py](../../tests/test_book_machine.py) | UC2 through the real API, a restart, and extensions 4a–4d | the specification of UC2 |
| [tests/test_state_machine.py](../../tests/test_state_machine.py) | every cell of the state-event table, and TC1–TC5 | the state-event table |

## How to run it

Python 3.10 or newer; nothing else to install. Run all commands in the root folder of the repository. They are written for
macOS, Linux and Git Bash on Windows; if `python3` is not found, write `python` or `py`.

Start the API. It creates the file `dormlaundry.db` with three demo machines (machine 3 is under repair) and three demo
residents:

```bash
python3 src/api.py
```

In a second terminal, resident 1 books machine 1:

```bash
curl -X POST http://localhost:8000/bookings -H "Content-Type: application/json" -d '{"residentId": 1, "machineId": 1, "startsAt": "2030-01-15T10:00"}'
```

The answer is `201 Created`:

```json
{
  "id": 1,
  "residentId": 1,
  "machineId": 1,
  "startsAt": "2030-01-15T10:00",
  "endsAt": "2030-01-15T12:00",
  "createdAt": "2026-12-08T20:55",
  "status": "Booked"
}
```

Resident 2 wants the same machine and slot (extension 4c):

```bash
curl -X POST http://localhost:8000/bookings -H "Content-Type: application/json" -d '{"residentId": 2, "machineId": 1, "startsAt": "2030-01-15T10:00"}'
```

The answer is `409 Conflict`, and nothing is stored:

```json
{
  "error": "the slot is already taken",
  "freeSlots": [
    "2030-01-15T08:00",
    "2030-01-15T12:00",
    "2030-01-15T14:00",
    "2030-01-15T16:00",
    "2030-01-15T18:00",
    "2030-01-15T20:00"
  ]
}
```

The booking survives a restart: stop the API with Ctrl+C, start it again, and ask for it:

```bash
curl http://localhost:8000/bookings/1
```

To start from the beginning, stop the API and delete `dormlaundry.db`. Run the tests (they use their own databases):

```bash
python3 -m unittest discover -s tests -v
```

```text
Ran 15 tests in 0.2s

OK
```

## The state machine in the code

The whole life cycle is decided in one place, `next_state()` in [src/bookings.py](../../src/bookings.py), with the same
seven arrows between states as the diagram:

```python
TRANSITIONS = {
    ("Booked", "checkIn"):      "InUse",      # guard: [slot has started], checked in change()
    ("Booked", "cancel"):       "Cancelled",  # guard: [slot has not started], checked in change()
    ("Booked", "closeMachine"): "Cancelled",
    ("Booked", "miss"):         "Missed",     # the time event at(startsAt + 15 min)
    ("InUse", "finish"):        "Completed",
    ("InUse", "endSlot"):       "Completed",  # the time event at(endsAt), finding F1
    ("InUse", "closeMachine"):  "Cancelled",  # finding F2
}
```

The "ignore" cells are in the set `IGNORED` right below it: the state stays the same. Every other pair is refused: these
are the "reject" cells and the one "n/a" cell. The test `test_every_cell` checks all 30 cells.

## Code against the models

Each row compares one thing in the models with the code. **Convergence** — the code is as designed.
**Divergence** — the code has something the models do not, or has it differently. **Absence** — the models have something
the code does not. Every difference has a decision: fix the code, fix the model, or accept it with a reason.

| # | In the models | In the code | Verdict | Decision |
|---|---|---|---|---|
| 1 | Lab 1, UC2, step 4 and extensions 4a–4d: four checks, each with its own answer | `book()` makes the four checks in the same order; 4c answers with `freeSlots`, 4d with `activeBookings` | convergence | — |
| 2 | Lab 2: class `Booking`, table `bookings`, the five values of `BookingStatus`; `/endsAt` is derived | the same table and columns in `db.py`, the same five values in its CHECK constraint; `endsAt` is computed in `as_booking()` and not stored | convergence | — |
| 3 | Lab 2 and ADR-001: at most one active booking per machine and slot (BR-2) | the index `one_active_booking_per_slot` in `db.py`; `book()` turns its refusal into the answer of 4c | convergence | — |
| 4 | Lab 3, state machine: 7 transitions between states, 2 guards | `TRANSITIONS` has the same 7 pairs; both guards are checked in `change()` | convergence | — |
| 5 | Lab 3, time events `at(startsAt + 15 min)` and `at(endsAt)` | the events are called `miss` and `endSlot` | divergence | **accept**: `at(…)` is UML notation and cannot be a name in a program that reads well. Comments in `TRANSITIONS` link the names |
| 6 | Lab 3: the time events fire at their moment | no timer runs. `pass_time()` is called at the start of `book()`, so a late booking becomes Missed only when somebody makes the next booking | absence | **accept** for the first version: the limit of two active bookings is always counted correctly. The price: until then `GET /bookings/{id}` can show an old status, and the message about a missed booking is late |
| 7 | Lab 3, sequence diagram: `POST /bookings` is answered with 201 or 409 | also 400 (a missing field, or a time that is not the start of a slot) and 404 (unknown resident or machine); also the operation `GET /bookings/{id}` | divergence | **accept**: 400 and 404 answer a broken client, not a step of the use case, because the resident chooses from the slots that the system shows. The GET is needed to show that the data survives a restart |
| 8 | Lab 1: UC1, UC3, UC4, UC5, UC6 | no API operations. For UC3 and UC4 the rules exist in `change()`; UC1, UC5 and UC6 are not built, and the only repair is demo data | absence | **accept**: the lab asks for one use case. The price: the manager cannot close a machine yet, so BR-6 is only half alive: a machine under repair is refused, but nothing puts it under repair |
| 9 | Lab 4: container Web App | not built: `curl` and the tests play the user | absence | **accept** for the first version: the API first, the pages next |
| 10 | Lab 4: relationship API → Messenger Service (HTTPS) | messages are written to `outbox` and stay there; nothing sends them | absence | **accept**: the external system is simulated. The stored messages can be checked in the table; a job that sends them is the next step |
| 11 | Lab 1, UC2, precondition: the resident is signed in | no sign-in: `residentId` comes in the request | absence | **accept** for the first version only: today anybody can book in anybody's name. This must be built before real use |
| 12 | BR-3: at most two active bookings per resident | only checked in `book()`; no index guards it | convergence | — The models say "the code counts them". The limit of this: this API handles one request at a time, but with several copies running, two simultaneous requests could give a resident a third booking |

**What the comparison showed.** The code and the models agree on the data, the states, the rules and the refusals of UC2.
The two divergences (rows 5 and 7) are accepted, because they do not change what a resident experiences. Five things are
not built yet (rows 6, 8, 9, 10 and 11); the sign-in and the timer are the ones that must come before real use.
