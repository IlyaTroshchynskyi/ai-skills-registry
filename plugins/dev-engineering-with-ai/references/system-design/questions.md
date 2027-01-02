# Thirty questions of a system design

Twelve questions go to the user, because only they know the answer. Eighteen follow from those answers:
compute them or propose them, then show them for correction. The numbers are those of the questions, 1 to
30. Questions for the user also carry their place among the twelve, which `design.json` uses.

The names in `code` are values of the calculation sheet.

Contents: [Frame](#frame) 1–4 · [Load and capacity](#load-and-capacity) 5–12 ·
[Promises](#promises) 13–17 · [Data](#data) 18–22 · [Operation](#operation) 23–30 ·
[Reference numbers](#reference-numbers)

## Frame

### 1. What problem, for whom, and why now? — ask, 1 of 12

- **Why:** without it every other answer is a guess. Vague goals turn into rework
  ([Azure](https://learn.microsoft.com/en-us/azure/well-architected/reliability/principles)).
- **Example:** "Clinics lose bookings by phone. We want patients to book online; the contract starts in
  May."
- **Listen for:** a measurable sign of success. If there is none, propose one.
- **Before designing anything,** look for a finished product that does the whole job. If there is one,
  say so at once: the cheapest architecture is the one nobody has to build.

### 2. Which three scenarios matter most, and what do we not build? — ask, 2 of 12

- **Why:** a long list of requirements hurts more than it helps
  ([Hello Interview](https://www.hellointerview.com/learn/system-design/in-a-hurry/delivery)).
- **Example:** "Book, cancel, remind. Not now: payments, chat with the doctor."
- **Listen for:** which scenario is critical. Reliability is promised per scenario, not for the whole
  system. A thing not built is one that could reasonably be a goal, not "the system must not fail".
- **Ask yourself what comes after the main scenario:** a cancelled booking, a returned product, a changed
  address, a refund. It often needs more rules than the scenario itself.

### 3. What is already fixed? — ask, 3 of 12

- **Ask for:** the cloud (AWS, Azure, Google Cloud, another one, own servers, or not chosen), the region,
  the languages and tools, a system that exists already, other systems to connect, the deadline.
- **Why:** this narrows the choice more than any number, and prices depend on it.
- **If no cloud is chosen:** propose the one the team knows. Without such a team, name two and say what
  would decide between them.
- **If a system exists:** the design has to say how to move from it without stopping, see 26.

### 4. Which three qualities win when they conflict? — ask, 4 of 12

- **Why:** reserve costs money, strict consistency costs time, checks slow down changes. A system that is
  best at everything does not exist.
- **How to ask:** "What is worst for the business: an hour of standstill, a lost order, a slow page, a
  data leak, or a release a month later?" Translate the answer into speed, reliability, cost, security,
  ease of change.
- **Write each as a sentence with a number and conditions:** "At 500 orders a second 99% are confirmed
  within a second" ([arc42](https://quality.arc42.org/articles/specify-quality-requirements)).
- **Test:** if no decision follows from the sentence, or it cannot be measured, it is not ready.

## Load and capacity

### 5. How many users now and in a year? — ask, 5 of 12

- **Ask for:** users a month, how many of them come on one day, now and in a year.
- **Example:** "Two hundred employees, all of them every working day."
- **Propose when unknown:** the design for a year ahead. An internal tool has a daily share near 100%.
  For a public product take the number from analytics. A guess is an assumption, and it depends on the
  product: 40–50% for a network people open every day, 3–10% for a shop.
- **Values:** `monthly_users`, `daily_share`, `active_days`: 365, or about 250 for an office.

### 6. What does one person do in a day, and how big is the data? — ask, 6 of 12

- **Ask for:** how often they look at something, how often they change something, whether there are files
  and how large, whether there is an hour or a day when everybody comes at once.
- **Example:** "Opens the calendar about 20 times, books twice, attaches a 2 MB scan once a week. Monday
  morning is the peak."
- **Values:** `reads_per_user`, `writes_per_user`, `row_kb`, `response_kb`, `busy_hour_share`. Count
  calls of the service, not clicks: one screen often makes several.
- **Peak:** 10% of a day's requests in the busiest hour is 2.4 times the average, 15% is 3.6 times.
  Popular rules such as "sales days are 10 times" have no source: mark them as assumptions.
- **Season:** if one week or month is different, add values for it, with its busiest day, and test the
  peak and the budget there. "Four times as many" has several readings: ask which one, or note yours as
  an assumption.

### 7. Reads against writes — derive

- **How:** `read_peak` against `write_peak`. Caches and copies scale reads; only splitting the data
  scales writes.

### 8. Stored data — derive

- **How:** records a day × size × how long they are kept, for each kind of data. Files separately from
  rows.
- **Watch for:** data that stops being read can move to cheaper storage or be reduced to a total. That is
  a product decision: ask.
- **Growth over n years at a yearly growth g:** first year × ((1 + g) ** n − 1) / g.

### 9. Traffic — derive

- **How:** responses × size, files separately. Files usually dominate both the channel and the bill.
- **Look first at:** a ready-made content delivery network, uploads straight to object storage,
  compression.

### 10. Memory for a cache — derive

- **First ask whether a cache is needed at all.** If one database serves `read_peak` with room to spare,
  leave the cache out and say so.
- **How:** hot objects × (size + key + about 85 bytes in Redis) × reserve 1.2–1.5
  ([Redis FAQ](https://redis.io/docs/latest/develop/get-started/faq/)). Managed services keep part of the
  memory of a node for themselves: take the number from their documentation.

### 11. Requests at the same time — derive

- **How:** requests a second × time of one request
  ([Little's law](https://en.wikipedia.org/wiki/Little%27s_law)): `requests_in_flight`.
- **Watch for:** machines × connections of each against what the database can hold. Beyond that, a
  ready-made connection pool.

### 12. Machines — derive

- **How:** `peak_rps` × processor time of one request ÷ target load. Above about 70% load waiting grows
  fast ([Gregg](https://www.brendangregg.com/usemethod.html)).
- **Reserve:** to survive the loss of one zone of Z, multiply by Z ÷ (Z − 1). Machines are lost whole:
  with two or three of them count what is left after the worst zone fails.
- **Small systems:** if one instance is enough for the load, take two only when the promise of question
  15 needs the second.

## Promises

### 13. Response time — propose

- **How:** in percentiles and with the load: "99% of answers within 300 ms at 200 requests a second". No
  source gives a "good" number for every product: derive it from question 4 and let the user correct it.
- **Several calls in one request:** the share of slow requests is 1 − (1 − p) ** n. With five calls each
  has to be on time in 99.8% of cases for the whole to be on time in 99%.
- **Distance:** about 1 ms between zones, 50 ms between regions of a continent, 100 ms across the
  Atlantic ([napkin-math](https://github.com/sirupsen/napkin-math)).

### 14. Availability of each critical scenario — propose

- **How:** multiply the contract availability (SLA) of every part the scenario cannot work without. Then
  promise less than the product. Each further nine costs much more
  ([SRE Book](https://sre.google/sre-book/embracing-risk/)).
- **Say** that an SLA is a contract, not a measurement, and that the product assumes independent
  failures. Microsoft keeps its numbers in the document linked from its SLA page, not on the page.
- **If nobody is on call,** a monthly percentage cannot be kept: one failure on a Friday evening breaks
  it. Promise hours per failure in working time instead.
- **In a 30-day month:** 99% is 7.2 hours of standstill, 99.9% is 43 minutes, 99.95% is 22 minutes,
  99.99% is 4.3 minutes.

### 15. How long may it stand still, and how much data may be lost? — ask, 7 of 12

- **Ask for both numbers, and for what an hour of standstill costs.**
- **Example:** "An hour is unpleasant but fine. A lost booking is not."
- **Three cases have three answers:** a zone or a machine fails, a person or a bug damages the data, a
  whole region is gone. Copies repeat damaged data: only recovery to a point in time helps there.
- **Compare money:** the yearly cost of a standby region against the cost of the outage it prevents, such
  as a day without the region. Say how many such outages a year would pay for it.

### 16. What happens when a part fails or slows down? — derive

- **How:** for each part: what the user sees, what the system does. A slow dependency is worse than a
  dead one, because it holds threads.
- **Rules:** a time limit on every call; retries in one place only, at most three attempts, with growing
  random pauses ([SRE Book](https://sre.google/sre-book/handling-overload/)); a repeated request changes
  nothing twice.

### 17. What happens above the expected load? — derive

- **How:** limits per user, limits on sizes, a clear "busy" answer. Name what is switched off first and
  what is protected until the end.

## Data

### 18. What must never be violated? — ask, 8 of 12

- **Ask with examples:** "Can one seat be sold twice? May a balance go below zero? Is it bad if a list is
  a minute old?"
- **Why:** strict rules belong to one database with transactions. Everything else may lag, which is
  cheaper and more reliable.
- **Listen for:** money, stock, unique names, access that was taken away.

### 19. Access patterns and the store — derive

- **How:** list the main queries, then choose. A relational database by default: it fits while the
  queries still change and rules span several rows. A key-value store when the queries are known, go by
  key, and the writes or the size do not fit one server.
- **Hard to undo:** the key by which data is split, the form of identifiers, how customers are separated.

### 20. An operation across several parts — derive

- **How:** if the parts share a database, one transaction. Otherwise write the data and a "to do" record
  in one transaction and send the record afterwards (transactional outbox,
  [microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)). The receiver has
  to tolerate the same message twice.

### 21. Is a queue needed? — derive

- **Needed when:** the user does not wait for the result, the work is slow, or several receivers need the
  event. Otherwise leave it out.
- **Check:** time to clear a backlog = backlog ÷ (capacity − incoming).

### 22. What is cached, how old may it be, and what if the cache is empty? — derive

- **Only if question 10 gave a cache.** Needed hit rate = 1 − what the database can take ÷ requests to
  the cache. If the database cannot live without the cache, the cache is a critical part and needs a
  copy.

## Operation

### 23. Who may do what? — ask, 9 of 12

- **Ask for:** kinds of users, what each may see and change, whether customers must be separated from
  each other, how people sign in.
- **Then derive:** the threats at each border and a target level of OWASP ASVS. Level 2 suits most
  applications, level 3 finance and health
  ([ASVS](https://raw.githubusercontent.com/OWASP/ASVS/master/5.0/en/0x03-What-is-the-ASVS.md)).
- **Look first at:** a ready-made sign-in service. Compute its price for `monthly_users`: some charge per
  user.

### 24. Which personal data, in which countries, for how long? — ask, 10 of 12

- **Ask for:** kinds of data, countries of the users, when it has to disappear.
- **Then derive:** the region; how a deletion reaches copies, caches, logs and backups, and after how
  many days it is complete.
- **The trade has laws of its own:** returns in a shop, records in medicine, receipts for money. You are
  no lawyer: list the questions for one.

### 25. How do we notice that it is unwell? — propose

- **How:** measure what the user feels: share of good answers, their time, age of the oldest waiting
  message. An alert for a person has to need an action ([SRE
  Book](https://sre.google/sre-book/monitoring-distributed-systems/)).
- **Check the volume of logs** before choosing a service: at a high load full logs can cost more than the
  machines.

### 26. How do we release, and how do we move from the old system? — propose

- **How:** two versions run at the same time, so a change of data goes in three steps: add, move, remove
  ([Fowler](https://martinfowler.com/bliki/ParallelChange.html)). A move from an existing system goes in
  steps that can each be undone, the most useful first.

### 27. What is the budget? — ask, 11 of 12

- **Ask for:** a limit a month, or what one user may cost.
- **Then derive:** the cost of every part from list prices, a test environment, a reserve, the total
  without tax, the cost per user, and the three largest items. A ready-made service that does not fit the
  budget is named with its price.

### 28. Who builds it and who is on call? — ask, 12 of 12

- **Ask for:** how many people, what they know, who answers at night.
- **Then derive:** one application or several. One by default. A separate part needs its own reason: a
  different load, a different team, a different level of protection
  ([Fowler](https://martinfowler.com/bliki/MonolithFirst.html)). Nobody on call at night means more
  managed services and a modest promise in question 14.

### 29. Which decisions are hard to undo? — propose

- **Typical:** the database and the split key, identifiers, separation of customers, region, public
  interface, sign-in. Each gets a page of its own. Decisions that are easy to undo are made quickly.

### 30. How do we check it, and what breaks first? — propose

- **How:** a load test at the computed peak, a switched-off zone under load, an empty cache, a recovery
  of the database with a stopwatch: only those that the design depends on.
- **At ten times the load:** name what breaks first, second and third, and roughly when growth gets
  there.

## Reference numbers

| What | Number | Source |
| --- | --- | --- |
| A million requests a day | about 12 a second | arithmetic |
| One database server, small writes | 1,000–10,000 a second, measure your own | [OpenBenchmarking](https://mail.openbenchmarking.org/result/2409281-PTS-PGBENCHC30&export=html) |
| One Redis node | about 100,000 operations a second | [Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) |
| Memory of one PostgreSQL connection | 1.3–7.6 MiB | [Freund](https://blog.anarazel.de/2020/10/07/measuring-the-memory-overhead-of-a-postgres-connection/) |
| Load of a server against waiting | 50%: 2 times, 70%: 3.3 times, 80%: 5 times, 90%: 10 times | [M/M/1](https://en.wikipedia.org/wiki/M/M/1_queue) |
| 1 KB × a million / a billion | 1 GB / 1 TB | arithmetic |
| 1 Gbit/s | 125 MB/s | arithmetic |

These are orders of magnitude. A number that decides something is measured, or stands among the
assumptions.
