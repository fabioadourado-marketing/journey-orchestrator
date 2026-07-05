# AI-Assisted B2B Lead Intelligence Engine

A Python prototype that interprets multi-channel B2B marketing behaviour,
classifies buying intent, recommends a next-best-action, and **validates its own
predictions against hidden synthetic ground truth**.

Built in the context of pharma instrumentation (container closure integrity,
laser headspace analysis), but the engine is industry-agnostic — the domain
logic lives in one swappable file.

---

## What it does

For every contact, from their raw behavioural events, the engine produces:

| Field | Meaning |
|---|---|
| `intent_score` | 0–100, how strong the buying intent looks |
| `journey_stage` | Awareness / Research / Evaluation / Sales-ready / Not relevant |
| `predicted_archetype` | active_buyer / researcher / tire_kicker / non_buyer |
| `application_interest` | which product area they engage with (CCI, Moisture, …) |
| `next_best_action` | Send to sales / Invite to workshop / Send case study / … |
| `explanation` | one plain-English sentence: *why* this classification |

Output is a business-facing CSV, sorted hottest-lead-first, that a marketing or
sales team can act on with no technical knowledge.

## How it is built

Each file has one job.

1. **`signals_catalog.py`** — the domain layer. 15 behavioural signals across web,
   email, form, webinar, social and sales, each with an intent weight, a journey
   stage, and a written rationale. This is where domain judgement is encoded and
   made auditable (e.g. regulatory-content engagement is weighted high because in
   a regulated market it signals compliance pressure, a real buying trigger).
2. **`generate_events.py`** — synthetic contacts and multi-channel event streams,
   each carrying a *hidden* true archetype and application. Includes deliberate
   behavioural **noise** so the data is realistically messy.
3. **`taxonomy_mapper.py`** — the real-data adapter (see below).
4. **`intent_engine.py`** — the brain. Reads observed behaviour only and produces
   all the fields above. Deliberately independent of how the data was generated,
   to keep validation honest.
5. **`validate.py`** — scores predictions against the hidden ground truth.
6. **`run.py`** — runs everything and writes the CSV.

## From synthetic to real data

In the synthetic demo, each event already carries a clean `application` tag. A
real Pardot / Salesforce implementation does not work that way — you get raw
activity rows (email clicks, form submits, page views, downloads) whose meaning
lives in campaign names, asset names, form names, URLs and email subjects.

`taxonomy_mapper.py` is the adapter that bridges that gap. It standardises a raw
activity record into the enriched event the engine consumes, inferring the
application from free text via a keyword map (checking the most reliable fields
first) and resolving which of the 15 catalog signals the row represents. Channel,
stage and intent weight are pulled from `signals_catalog` — the single source of
truth — not redefined here.

Two deliberate choices worth noting: short, ambiguous tokens ("aw", "o2", "aps")
are matched on **word boundaries**, so they never fire inside "software" or
"apps"; and an email click on a webinar-invite email is treated as email
engagement, **not** as attendance — a click is interest, attendance is a separate
confirmed activity. In production the flow becomes:
`Pardot export → map_raw_event → standardised events → intent_engine`.

## The point: judgement over tooling

Raw label-match accuracy is ~68%. But most "errors" are not errors: when a
contact labelled *tire_kicker* explicitly requests a demo, the engine calling
them *sales-ready* is the **correct operational decision** — the behaviour
justifies it, even though the hidden label disagrees. Counting those, operational
accuracy is ~95%.

The gap between the two numbers is the finding. A 90-day behaviour window is a
noisy signal of true intent. The system does not just predict — it checks whether
its predictions are reasonable, and it reports its own limits honestly (the
remaining misses are real buyers who stayed quiet in the window).

## Run it

```bash
cd src
python run.py
```

Reproducible (`random.seed(42)`); no third-party dependencies.
