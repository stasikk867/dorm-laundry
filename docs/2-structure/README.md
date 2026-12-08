# Lab 2 — Structure and data

## Class diagram (domain model)

```mermaid
classDiagram
    direction LR
    class Manager {
        name
        messengerHandle
    }
    class LaundryRoom {
        name
        opensAt
        closesAt
    }
    class Machine {
        number
        /underRepair
    }
    class Repair {
        reason
        startedAt
        finishedAt
    }
    class Resident {
        name
        messengerHandle
        roomNumber
    }
    class Booking {
        startsAt
        /endsAt
        createdAt
        status : BookingStatus
    }
    class BookingStatus {
        <<enumeration>>
        Booked
        InUse
        Completed
        Cancelled
        Missed
    }
    Manager "1" -- "0..*" LaundryRoom : looks after
    LaundryRoom "1" -- "0..*" Machine : houses
    Machine "1" -- "0..*" Repair : undergoes
    Resident "1" -- "0..*" Booking : makes
    Booking "0..*" -- "1" Machine : is for
    Booking ..> BookingStatus
```

How to read it:

- A **Manager** looks after any number of **LaundryRooms**; a laundry room is looked after by exactly one manager.
- A **LaundryRoom** houses any number of **Machines**; a machine is housed in exactly one laundry room.
- A **Machine** undergoes any number of **Repairs** over time; a repair belongs to exactly one machine.
- A **Resident** makes any number of **Bookings** over time; a booking is made by exactly one resident.
- A **Booking** is for exactly one **Machine**; a machine has any number of bookings.
- `/endsAt` and `/underRepair` are **derived**: a booking ends 2 hours after `startsAt` (BR-1); a machine is under repair
  while it has a repair without `finishedAt`.
- A slot is not a class. It has no facts of its own: all slots follow from the opening hours, and the slot of a booking is
  its `startsAt`.
- There is **no composition**, on purpose. Bookings and repairs are history: they must not disappear together with a
  machine.

Rules that the diagram cannot show: a machine has at most one active booking for a slot (BR-2), and a resident has at most
two active bookings (BR-3).

## ERD

```mermaid
erDiagram
    managers ||--o{ laundry_rooms : "looks after"
    laundry_rooms ||--o{ machines : houses
    machines ||--o{ repairs : undergoes
    residents ||--o{ bookings : makes
    bookings }o--|| machines : "is for"
    managers {
        integer id PK
        text name
        text messenger_handle UK
    }
    laundry_rooms {
        integer id PK
        integer manager_id FK
        text name UK
        text opens_at
        text closes_at
    }
    machines {
        integer id PK
        integer laundry_room_id FK
        integer number "unique within a laundry room"
    }
    repairs {
        integer id PK
        integer machine_id FK
        text reason
        text started_at
        text finished_at "empty while the repair goes on"
    }
    residents {
        integer id PK
        text name
        text messenger_handle UK
        text room_number
    }
    bookings {
        integer id PK
        integer resident_id FK
        integer machine_id FK
        text starts_at
        text created_at
        text status
    }
    outbox {
        integer id PK
        text recipient
        text text
        text created_at
        text sent_at "empty until the message is sent"
    }
```

`outbox` holds the messages that wait to be sent (UC2, extension 6a). It is a technical table, so it is in the ERD and not
in the class diagram. Times are stored as text, for example `2030-01-15T10:00`, because SQLite has no type for dates.

## From the class diagram to the ERD

| In the class diagram | In the ERD | Rule used |
|---|---|---|
| class `LaundryRoom` | table `laundry_rooms` | a class becomes a table; its name is plural and snake_case |
| — (a domain class shows no identifier) | `id` PK in every table | a table needs a key, so that other tables can point to a row |
| `Booking.startsAt` | `bookings.starts_at` | an attribute becomes a column |
| `messengerHandle` of a resident or a manager; `name` of a laundry room | UK | a value that must not repeat becomes a unique key |
| `Manager "1" -- "0..*" LaundryRoom` | `laundry_rooms.manager_id` FK | one-to-many: the foreign key is on the "many" side |
| `LaundryRoom "1" -- "0..*" Machine` | `machines.laundry_room_id` FK | one-to-many |
| `Machine "1" -- "0..*" Repair` | `repairs.machine_id` FK | one-to-many |
| `Resident "1" -- "0..*" Booking` | `bookings.resident_id` FK | one-to-many |
| `Booking "0..*" -- "1" Machine` | `bookings.machine_id` FK | one-to-many |
| `status : BookingStatus` | `bookings.status` | an enumeration becomes a column with a fixed list of values |
| `/endsAt`, `/underRepair` | — | derived: computed when needed, not stored |

**Rules that the keys cannot enforce — and where they are enforced:**

- **At most one active booking per machine and slot (BR-2):** a partial unique index in the database,
  `one_active_booking_per_slot` (see [src/db.py](../../src/db.py) and
  [ADR-001](../4-architecture/README.md)). An ordinary unique key would be wrong: after a cancellation the same slot may
  be booked again.
- **At most two active bookings per resident (BR-3):** the code counts them before it stores a new one
  ([src/bookings.py](../../src/bookings.py)).
- **A laundry room opens before it closes:** a CHECK constraint on `laundry_rooms`.
