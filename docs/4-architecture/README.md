# Lab 4 — Architecture

The model is one text file: [workspace.dsl](workspace.dsl) (Structurizr DSL). Both pictures below are **views of that
one model**, exported from it.

## System context view

Who uses DormLaundry, and which other system does it need?

![System context view](context.svg)

## Container view

What runs inside DormLaundry, with which technology, and who talks to whom?

![Container view](containers.svg)

| Container | Technology | What it is responsible for |
|---|---|---|
| **Web App** | HTML, JavaScript | the pages that residents and the manager see; no business rules |
| **API** | Python | the business rules: who may book what, the life cycle of a booking, the messages to residents |
| **Database** | SQLite | everything the system must remember; it also guards the rule "one active booking per machine and slot" |

How the model agrees with the other labs:

- The persons and the external system are the actors of the [use case diagram](../1-requirements/README.md).
- The containers are the participants of the [sequence diagram](../3-behavior/README.md), and each message of that diagram
  runs along a relationship of this view.

## ADR-001 — A unique index in the Database decides who gets a slot

**Status:** accepted

**Context.** Two residents must never hold the same machine for the same slot (BR-2): this is the main problem of the
paper list. UC2 checks it in step 4 and stores the booking in step 5. Between these two steps another request can store a
booking for the same slot (extension 4c), and then a check in the code has seen a slot that is no longer free. Popular
evening slots make this likely. The rule must still allow a slot to be booked again after a cancellation.

**Decision.** The Database guards the rule with a partial unique index on `bookings (machine_id, starts_at)` that covers
only the statuses Booked and InUse. The API still checks first, to give the usual refusal without trying to store anything.
If the index refuses the insert, the API gives the same answer as for extension 4c.

**Consequences.**

- ✓ A double booking is impossible, even if several copies of the API run or somebody forgets the check in new code.
- ✓ Nothing is locked while a resident is still choosing a slot.
- ✗ The rule lives in two places, the index and the check in the API. Whoever changes it must change both.
- ✗ The index compares only the start of a slot; it cannot see that 10:00–12:00 and 11:00–13:00 overlap. So slots must
  stay on a fixed grid (BR-1), and slots of different lengths would need a new decision.
- ✗ Not every database has partial indexes (MySQL does not), so moving to another one is harder.

**Alternatives that were rejected.** *Check only in the API:* simpler, but two simultaneous requests can both pass the
check. *A lock in the memory of the API:* works only while exactly one copy of the API runs. *Reserve the slot while the
resident is choosing:* needs one more state and one more timeout, and abandoned reservations would block slots.

**Where it is visible in the models:** the rule under the [ERD](../2-structure/README.md), the note in the last branch of
the [sequence diagram](../3-behavior/README.md), and the index `one_active_booking_per_slot` in
[src/db.py](../../src/db.py).
