# The format of design.json

`design.py new` writes the starting file. Everything else is generated from it, so a changed answer
changes one place. Texts are in the user's language, names and ids in small Latin letters.

## Answers

```json
{"question": 7, "topic": "Standstill", "answer": "One hour, no lost bookings", "source": "user"}
```

`question` is the place among the twelve. `source` is `user`, `description` (it was in their first
message and they did not object) or `assumption`, which needs `check`: how to find out. If half of an
answer is theirs and half is your guess, write two entries with the same number.

## Values

A value has a `label`, a `section`, a `unit`, and either a number with its source or a formula:

```json
"daily_share": {"label": "Share who come on one day", "section": "load", "unit": "%", "value": 0.4, "source": "answer 5"},
"zones": {"label": "Zones", "section": "compute", "unit": "", "value": 2, "source": "choice", "why": "One may fail"},
"cpu_ms": {"label": "Processor time of a request", "section": "compute", "unit": "ms", "value": 10,
           "source": "assumption", "check": "Load test one instance"},
"daily_users": {"label": "Users a day", "section": "load", "unit": "people", "formula": "monthly_users * daily_share"}
```

- `source` is one of four. `answer 1` to `answer 12`: the user said this number. `assumption` with
  `check`: you guessed it, also when you turned their words into a number ("half a day" into 4 hours).
  `choice` with `why`: you decided it, such as two zones. Or the address of a page.
- `answer 5` is allowed only if the answer itself is theirs. If it is an assumption, so are its numbers.
- Shares have the unit `%` and are written as 0.4, not 40.
- A formula has names, numbers, `+ - * / **`, brackets, `min max ceil floor round sqrt log` and
  `cost(amount, price_name)`.
- A number inside a formula shows no source, so a guess or a limit there is a value of its own:
  `hot_share`, not 0.2. Conversions such as 1000 or 3600 and plain counts may stay. `build` lists the
  others.
- Both sides of a goal have one unit. Money in two currencies needs a rate: a value with the unit `€/$`
  and a source, and a formula that multiplies by it.
- The starting values are an offer: remove those the system does not need, add those it does. `build`
  names values that nothing uses. Keep `value: null` only while the answer is open.

## Prices

`prices.py` prints an entry that fits after you shorten its `label` and remove `usage` or `region`:

```json
"cdn_traffic": {"label": "CDN traffic price", "unit": "GB", "currency": "$",
                "tiers": [[10240, 0.085], [null, 0.08]],
                "source": "https://...", "date": "2027-01-31"}
```

A tier is the upper limit of the amount and the price of one unit up to it. The last limit is `null`.
`currency` is `$`, `€` or `£`, as on the page of the provider.
Mind the unit: with "10K" both the price and the limits count tens of thousands, so divide the price and
multiply the limits. Look whether a service has more than one price line: a licence, a base fee, traffic.

## What the documents show

- `key_values`: 5–8 names, the numbers a reader needs. Assumptions are ranked by the goals they can
  break, then by their effect on these.
- `budget`: the names of the cost items, the total last.
- `goals`: `{"label": "Budget", "actual": "monthly_cost", "limit": "budget_limit", "rule": "at most"}`,
  or `"at least"`. A promise that only a test can show has `"proof": "load test before the launch"` in
  place of `actual`.
- `choices`: one row for every ready-made service that was considered, also a rejected one: `{"need":
  "Sign-in", "option": "Cognito", "decision": "reject", "why": "<!-- =sign_in_cost --><!-- / --> a
  month"}`. A monthly price in `why` is a value with a formula, shown by its mark, so that it follows the
  answers. The price of one unit may be typed. `decision` is `take`, `partly`, `reject`, or `try_first`
  for a finished product that may make the whole system unnecessary.
- `decisions`: file names in `docs/decisions/`, such as `"0001-one-database.md"`.
- `words`: the words that the generated documents use. For a language other than English translate all of
  them in the first step. `language` is its code, such as `en` or `de`; it also sets how numbers are
  written.

## The system

```json
"system": {
  "name": "Booking", "does": "Lets patients book a visit",
  "people": [{"id": "patient", "name": "Patient", "does": "Books and cancels"}],
  "external": [{"id": "letters", "name": "Mail service", "technology": "SES", "does": "Delivers reminders"}],
  "parts": [
    {"id": "app", "name": "Application", "technology": "Django, ECS Fargate", "does": "Calendar and bookings",
     "kind": "service", "ready_made": false, "why": "The booking rules are ours"},
    {"id": "database", "name": "Database", "technology": "RDS PostgreSQL", "does": "Bookings, patients",
     "kind": "store", "ready_made": true}],
  "links": [
    {"from": "patient", "to": "app", "what": "Books a visit", "how": "HTTPS"},
    {"from": "app", "to": "database", "what": "Keeps bookings", "how": "SQL"},
    {"from": "app", "to": "letters", "what": "Sends reminders", "how": "HTTPS"}],
  "deployment": {
    "places": [{"id": "aws", "name": "AWS"}, {"id": "frankfurt", "name": "Frankfurt", "inside": "aws"}],
    "placed": [{"part": "app", "place": "frankfurt", "note": "2 instances"},
               {"part": "database", "place": "frankfurt", "note": "with a standby"}],
    "links": [{"from": "patient", "to": "app_frankfurt", "what": "Books a visit"}]}}
```

- `kind` is `service`, `store` or `queue`. A part that the team builds has `ready_made: false` and `why`.
- A part is something that runs or stores data on its own. Modules inside one application are not parts.
  Draw what a request passes, what holds data, and whatever is a large item of the budget, such as a
  balancer. Keys, images and logs are named in the text.
- A placed part gets the id `<part>_<place>`; `deployment.links` use these ids, and those of people and
  external systems. Draw the links that explain the placement, not all of them, each with two or three
  words in `what`. A place, a person and an external system cannot share an id.
- `"background": true` draws a dashed line: copies, backups, scheduled work.
- Keep `what` under 40 characters. Leave out lines back to a person, such as "delivers mails": they pull
  the person to the bottom of the picture.
- `extra_diagrams`: `{"id": "order_states", "title": "...", "mermaid": "stateDiagram-v2\n  ..."}` for
  states or entities with complex rules, or for the components of the one most complex part. Usually
  empty.
