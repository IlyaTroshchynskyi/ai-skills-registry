---
paths:
  - "**/*service*.{js,ts,py}"
  - "**/services/**/*.{js,ts,py}"
---

# One service per use case

A **service** runs the steps of one use case: load, check, write, in that order. "Place an order" and
"refund an order" are two use cases, even though both work with an order.

The examples come from a shop whose code is split into modules: `orders/` holds the service and the
repository of orders, `orders/refunds/` is a topic folder inside it. An established layout of the project
wins over this one: where all services share one folder, a topic is a file there.

## Where the code goes

Take the first line that matches:

1. **A business rule that needs no database** - a rules class, below.
2. **A use case with its own checks, permissions or side effects** - its own service in a topic folder,
   as `orders/refunds/` has.
3. **A method that brings private methods nobody else calls** - its own class in the topic folder.
4. **A large read that only shapes data for a screen** - a topic service that loads the data and a
   rules class that builds the output.
5. **Anything else** - the module's own service.

## Rules class

Related rules of one topic live in one class, so the class shows what belongs together: `RefundPolicy`
says whether an order can be refunded, how much and until when.

- The name says what the class decides or builds: `OrderValidator`, `CarrierSelection`.
- Data comes in as arguments. The constructor takes other rules classes or settings, as
  `RefundLetterBuilder` takes `RefundPolicy`.
- The calling service loads what the rules need and passes it in. A rules class that read the
  database itself would run one query per item in a loop, and inside a transaction it would read
  through another connection, past the locked row.
- When a decision needs a read in the middle, the class is a service: name it `…Service` and inject
  its collaborators.
- One function that several modules share stays a function, such as `is_business_day`.

## Limits of a split

- Over 500 lines or more than four constructor collaborators, check the service against the list
  above. When everything serves one use case, it stays whole.
- A split is composition: the service calls the new class. Moved methods go to a class of their own
  topic, never to a base service.
- A topic service holds a whole use case. One class per method is too fine.
- A new class owns a decision, such as "can this order be refunded" or "which carrier delivers it".
  When it decides nothing - it only hands data back to the class it left, or its one caller only
  passes the result on - undo the split: a private method is enough.
- Another module's data comes through the service that owns it, injected in the constructor, as
  `InvoiceService` takes `OrderService` to read an order.
- Between the module's root service and a topic service the import goes one way only, or the two
  close a cycle.

Existing services that break these rules are split only when the task asks for it or the change
already touches that use case.
