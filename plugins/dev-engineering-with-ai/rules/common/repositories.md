---
paths:
  - "**/*repository*.{js,ts,py}"
  - "**/repositories/**/*.{js,ts,py}"
  - "**/*service*.{js,ts,py}"
  - "**/services/**/*.{js,ts,py}"
---

# One repository per aggregate

An **aggregate** is data that has to change together to stay valid. An order's lines and its status are
one aggregate: a new line is refused after payment, so both are checked and written under one `version`.
A reservation of goods in the warehouse is another: it expires and the order stays the same.

The examples come from a shop whose code is split into modules: `orders/` holds the service and the
repository of orders, `orders/reservations/` is a topic folder inside it. An established layout of the
project wins over this one: where all repositories share one folder, a topic is a file there.

## Where a query goes

Take the first line that matches:

1. **It writes another module's aggregate** - that module's service and repository, with the open
   transaction passed in.
2. **Its table has its own lifecycle** - rows come and go while the aggregate's row stays the same.
   It gets its own repository in a topic folder of the same module.
3. **It is a report read** - it joins another aggregate and returns a shape that is not this
   aggregate: counts, a summary, another aggregate's rows. It goes to a class that only reads, in a
   topic folder, from the first query; the queries of one report share that class. A read that a
   write decides on is not a report read and stays in the repository.
4. **Anything else** - the aggregate's own repository. This includes a lookup by id and a list of the
   aggregate's own rows, joined names included.

## Where the file goes

A second repository of a module sits next to the service that uses it, in a folder named after the
topic: `orders/reservations/` holds both. The module's root keeps the aggregate's own repository. Other
code, the module's own root service included, goes through the topic's service.

## Limits of a split

- All writers of one row live in one repository, a JSON column of the row included, so the status check
  and the `version` bump stay in one place.
- A report read class is a plain class with `SELECT`s over the same tables. That is the whole
  pattern: CQRS layers, separate stores and one class per query are out of scope.
- Over 500 lines, check the repository against the list above. When every query is where the list
  puts it, the file stays whole.

Existing repositories that break these rules are moved only when the task asks for it or the change
already touches those queries.
