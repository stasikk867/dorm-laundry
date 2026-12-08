# DormLaundry

DormLaundry is a small web system for booking the washing machines of one dormitory. Residents book a machine for a
two-hour slot; the manager closes a broken machine for repair and returns it to service. Today this is done with a paper
list on the laundry room door: two residents come for the same machine, people sign up and never show up while the
machine stands empty, and nobody learns that a machine is broken until they arrive with a full basket.

| | |
|---|---|
| **Author** | Костиль Танасій, ІПЗ-32 |
| **Roles** | Resident, Manager |
| **Main use case** | UC2 Book Machine |
| **Entity with a life cycle** | Booking: Booked → InUse → Completed; or Cancelled, or Missed |
| **External system** | Messenger Service (simulated: the code stores each message in a table instead of sending it) |

## Labs

| Lab | What is in it | Page |
|---|---|---|
| 1 — Requirements | use case diagram; specification of UC2 | [docs/1-requirements](docs/1-requirements/README.md) |
| 2 — Structure and data | class diagram; ERD; how one maps to the other | [docs/2-structure](docs/2-structure/README.md) |
| 3 — Behavior | sequence diagram of UC2; state machine of Booking; state-event table with three findings | [docs/3-behavior](docs/3-behavior/README.md) |
| 4 — Architecture | C4 model: system context and container views; one decision record | [docs/4-architecture](docs/4-architecture/README.md) |
| 5 — Build and check | the code of UC2, its tests, and the code compared with the models | [docs/5-build](docs/5-build/README.md) |

How AI was used: [docs/ai-log.md](docs/ai-log.md).

## Business rules

| # | Rule |
|---|---|
| BR-1 | A slot lasts 2 hours. The first slot of a day starts when the laundry room opens, the next ones follow without a gap, and the last one ends no later than the room closes. |
| BR-2 | A machine has at most one active booking for a slot. A booking is active while it is Booked or InUse. |
| BR-3 | A resident has at most two active bookings. |
| BR-4 | A booking without a check-in within 15 minutes after the start of its slot becomes Missed. |
| BR-5 | A resident can check in only after the slot has started, and can cancel only before it starts. |
| BR-6 | A machine under repair cannot be booked. Closing a machine for repair cancels all its active bookings, and their residents are notified. |
| BR-7 | A booking that is still InUse at the end of its slot becomes Completed by itself. |
