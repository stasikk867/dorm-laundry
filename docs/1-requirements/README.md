# Lab 1 — Requirements

## Use case diagram

![Use case diagram](use-case-diagram.svg)

Source: [use-case-diagram.puml](use-case-diagram.puml)

| Actor | Kind | What they want from the system |
|---|---|---|
| **Resident** | primary, a person | wash clothes at a known time, without queueing |
| **Manager** | primary, a person | take a broken machine out of use and bring it back after the repair |
| **Messenger Service** | supporting, an external system | the system uses it to send messages to residents |

## Use case specification: UC2 Book Machine

| Field | Content |
|---|---|
| **Primary actor** | Resident |
| **Level** | user goal |
| **Precondition** | The resident is signed in. |
| **Success guarantee** | A booking with the status Booked is stored for this resident, this machine and this slot. A confirmation message for the resident is stored and will be sent. |

**Main success scenario**

1. Resident chooses a laundry room and a day.
2. System shows the free slots of every machine in that laundry room.
3. Resident chooses a machine and a free slot and submits the booking.
4. System checks that the slot has not started, that the machine is not under repair, that the slot is still free, and
   that the resident has fewer than two active bookings.
5. System stores the booking with the status Booked.
6. System sends the resident a confirmation through the Messenger Service.
7. System shows the resident the booking and its status.

**Extensions**

- **4a.** The slot has already started: System says so. The use case continues at step 2.
- **4b.** The machine is under repair: System says so. The use case continues at step 2.
- **4c.** Another resident has taken the slot meanwhile: System says so and shows the remaining free slots of that
  machine on that day. The use case continues at step 3.
- **4d.** The resident already has two active bookings: System refuses the new booking and shows the two existing ones.
  The use case ends.
- **6a.** The message cannot be sent now: System keeps the booking and sends the message later. The use case continues at
  step 7.

**Words used above.** *Slot*: two hours in which a machine can be used; the slots of a day follow from the opening hours
(BR-1). *Free slot*: a slot that has not started and for which the machine has no active booking. *Active booking*: a
booking that is Booked or InUse. *Under repair*: the machine has a repair that is not finished.
The business rules (BR-1 … BR-7) are on the [front page](../../README.md).
