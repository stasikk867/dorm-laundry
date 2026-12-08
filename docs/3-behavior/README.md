# Lab 3 — Behavior

## Sequence diagram: UC2 Book Machine

```mermaid
sequenceDiagram
    actor Resident
    participant Web as Web App
    participant API
    participant DB as Database
    participant Messenger as Messenger Service

    Note over Resident,Web: the free slots are on the screen (steps 1–2)
    Resident->>Web: book(machine, slot)
    Web->>API: POST /bookings
    API->>DB: read the machine, its repairs and bookings, and the resident's active bookings
    DB-->>API: rows
    alt the slot has started (4a) or the machine is under repair (4b)
        API-->>Web: 409 Conflict, with the reason
        Web-->>Resident: shows the reason
    else the slot is taken (4c)
        API-->>Web: 409 Conflict, with the remaining free slots
        Web-->>Resident: shows the remaining free slots
    else the resident has two active bookings (4d)
        API-->>Web: 409 Conflict, with the two active bookings
        Web-->>Resident: shows the two active bookings
    else the booking is allowed
        API->>DB: insert the booking (Booked) and the message for the resident
        Note over API,DB: if the unique index refuses the insert, the answer is that of 4c (ADR-001)
        DB-->>API: saved
        API-->>Web: 201 Created, with the booking
        Web-->>Resident: shows the booking and its status
    end
    Note over API,Messenger: later, outside this request
    API-)Messenger: send the confirmation to the resident
```

How it follows the use case:

| Use case | In the diagram |
|---|---|
| steps 1–2: the resident chooses a room and a day, the system shows the free slots | not drawn: the note at the top says where the diagram starts. This part is the same as UC1 Browse Free Slots |
| steps 3–4: the resident submits, the system checks | `book`, `POST /bookings`, the read from the database |
| extensions 4a and 4b: the slot has started; the machine is under repair | the first branch of `alt`: `409 Conflict`, with the reason |
| extension 4c: the slot is taken | the second branch: `409 Conflict`, with the remaining free slots. The note in the last branch is the same extension, noticed a moment later |
| extension 4d: two active bookings | the third branch: `409 Conflict`, with the two active bookings |
| steps 5 and 7: store, show | the last branch: the insert, `201 Created` |
| step 6 and extension 6a: confirm, even when the messenger is down | the message is stored with the booking and sent later, asynchronously |

Web App, API and Database are the containers of the [C4 model](../4-architecture/README.md); Resident is one of its
persons, and Messenger Service is its external system.

## State machine: Booking

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Booked : book / notify resident
    Booked --> InUse : checkIn [slot has started]
    Booked --> Cancelled : cancel [slot has not started]
    Booked --> Cancelled : closeMachine / notify resident
    Booked --> Missed : at(startsAt + 15 min) / notify resident
    InUse --> Completed : finish
    InUse --> Completed : at(endsAt)
    InUse --> Cancelled : closeMachine / notify resident
    Completed --> [*]
    Cancelled --> [*]
    Missed --> [*]
```

The states are the values of `BookingStatus` in the [class diagram](../2-structure/README.md).

- `checkIn`, `cancel` and `finish` come from the resident (UC4, UC3, UC4). `closeMachine` comes from the manager, who
  closes the machine for repair (UC5).
- `at(…)` is a time event: it fires at a given moment. It is not `after(15 min)`, because the 15 minutes count from the
  start of the slot, not from the moment the booking was made.
- The first arrow has no guard: the checks of UC2, step 4, happen before a booking exists.

## State-event table

**→ State**: a transition. **reject**: the user gets an error, nothing changes. **ignore**: nothing changes, no error.
**n/a**: the event cannot occur in this state.

| State \ Event | checkIn | cancel | finish | closeMachine | at(startsAt + 15 min) | at(endsAt) |
|---|---|---|---|---|---|---|
| **Booked** | → InUse, if the slot has started; else reject | → Cancelled, if the slot has not started; else reject | reject | → Cancelled | → Missed | n/a |
| **InUse** | reject | reject | → Completed | → Cancelled (F2) | ignore | → Completed (F1) |
| **Completed** | reject | reject | reject | ignore | ignore | ignore |
| **Cancelled** | reject | reject | reject | ignore | ignore | ignore |
| **Missed** | reject (F3) | reject | reject | ignore | ignore | ignore |

- **n/a**: a booking cannot be Booked at the end of its slot; 15 minutes after the start it is InUse or Missed.
- **ignore**: the clock reaches these moments for every booking, and closing a machine concerns all its bookings. For a
  booking that does not need the event any more, it is harmless.

## Findings

| # | Cell | What the table showed | Decision |
|---|---|---|---|
| **F1** | InUse × at(endsAt) | Residents will forget to press "finish". With `finish` as the only way out, such a booking would stay InUse forever and count against the limit of two active bookings (BR-3): after two forgotten washes the resident could never book again. | **→ Completed.** The transition InUse → Completed : at(endsAt) is in the diagram, and the rule is BR-7. |
| **F2** | InUse × closeMachine | A machine usually breaks **while it is washing**, so the manager closes it when a booking is InUse, not only Booked. Rejecting would mean that a broken machine cannot be closed. | **→ Cancelled / notify resident.** The wash did not succeed, so Completed would be false. The transition is in the diagram; BR-6 says "all its active bookings". |
| **F3** | Missed × checkIn | A resident arrives 16 minutes late and tries to check in from a page that still shows Booked. | **Reject.** The code must check the current state at the moment of the change, not the state on the resident's screen. |

## Tests that follow from the model

| Test | Events | Expected | Covers |
|---|---|---|---|
| TC1 | book, checkIn, finish | Completed | the main path |
| TC2 | checkIn one minute before the start; cancel at the start; cancel one minute before the start | rejected; rejected; Cancelled | both guards |
| TC3 | book, checkIn, the slot ends | Completed | F1 |
| TC4 | book, checkIn, closeMachine | Cancelled; a message for the resident is stored | F2 |
| TC5 | book, 15 minutes of the slot pass, checkIn | Missed; checkIn is rejected | BR-4, F3 |

They are automated in [tests/test_state_machine.py](../../tests/test_state_machine.py).
