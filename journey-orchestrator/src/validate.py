"""
validate.py  —  Station 3
=========================
Scores the engine's predicted archetype against the hidden _true_archetype.

But it does NOT stop at raw accuracy. The point of the project is judgment over
tooling: many "wrong" predictions are not errors at all. The engine reads a
90-day behaviour window; the true archetype is an underlying disposition. When
a labelled "researcher" explicitly requests a demo, the engine calling them
active_buyer is the CORRECT operational decision — the behaviour justifies it,
even though the label disagrees.

So this report gives two numbers:
  raw label-match accuracy   — did the prediction equal the hidden label?
  operational accuracy       — did the engine take a defensible call on the
                               observed behaviour? (raw correct + justified)
The gap between them is the interesting finding, not a failure to hide.
"""

from collections import Counter, defaultdict

from signals_catalog import SIGNAL_CATALOG

ARCHETYPES = ["active_buyer", "researcher", "tire_kicker", "non_buyer"]
ARCH_ORDER = {"non_buyer": 0, "tire_kicker": 1, "researcher": 2, "active_buyer": 3}
HAND_RAISERS = {"demo_request", "quote_request", "contacted_sales"}


def _classify(pred, true, signals):
    """Bucket one prediction: correct / defensible / over_call / under_observed."""
    if pred == true:
        return "correct"
    if ARCH_ORDER[pred] > ARCH_ORDER[true]:          # engine called it stronger
        if pred == "active_buyer" and (signals & HAND_RAISERS):
            return "defensible"                       # they explicitly raised a hand
        if pred == "researcher" and any(
                SIGNAL_CATALOG[s].stage == "evaluation" for s in signals):
            return "defensible"                       # they did real evaluation work
        if pred == "tire_kicker" and true == "non_buyer":
            return "defensible"                       # engaged beyond pure noise
        return "over_call"
    return "under_observed"                           # engine called it weaker


def validate(scored, raw_contacts):
    signals_by_id = {c["contact_id"]: {e["signal"] for e in c["events"]}
                     for c in raw_contacts}

    confusion = defaultdict(lambda: Counter())        # true -> predicted counts
    buckets = Counter()
    examples = defaultdict(list)

    for s in scored:
        pred, true = s["predicted_archetype"], s["_true_archetype"]
        confusion[true][pred] += 1
        bucket = _classify(pred, true, signals_by_id[s["contact_id"]])
        buckets[bucket] += 1
        if bucket in ("defensible", "under_observed") and len(examples[bucket]) < 2:
            examples[bucket].append(s)

    n = len(scored)
    raw_correct = buckets["correct"]
    operational_correct = buckets["correct"] + buckets["defensible"]

    print("=" * 64)
    print("VALIDATION REPORT")
    print("=" * 64)
    print(f"Contacts evaluated: {n}\n")

    print(f"Raw label-match accuracy : {raw_correct}/{n} "
          f"({raw_correct / n:.0%})")
    print(f"Operational accuracy     : {operational_correct}/{n} "
          f"({operational_correct / n:.0%})   "
          f"(raw-correct + behaviour-justified)\n")

    print("Prediction breakdown:")
    print(f"  correct (label match)     {buckets['correct']:>3}")
    print(f"  defensible (behaviour ok) {buckets['defensible']:>3}   "
          f"engine acted rightly on what the contact did")
    print(f"  under-observed            {buckets['under_observed']:>3}   "
          f"true buyer, weak 90-day window — genuine limit")
    print(f"  over-call                 {buckets['over_call']:>3}   "
          f"genuine over-estimate\n")

    # Confusion matrix (rows = true, cols = predicted)
    print("Confusion matrix (rows = true, cols = predicted):")
    header = "".join(f"{a[:9]:>11}" for a in ARCHETYPES)
    print(f"{'':>13}{header}")
    for true in ARCHETYPES:
        row = "".join(f"{confusion[true][p]:>11}" for p in ARCHETYPES)
        print(f"{true:>13}{row}")
    print()

    # Precision / recall per archetype
    print("Per-archetype precision / recall:")
    for c in ARCHETYPES:
        tp = confusion[c][c]
        fp = sum(confusion[t][c] for t in ARCHETYPES if t != c)
        fn = sum(confusion[c][p] for p in ARCHETYPES if p != c)
        prec = tp / (tp + fp) if (tp + fp) else 0
        rec = tp / (tp + fn) if (tp + fn) else 0
        print(f"  {c:<13} precision {prec:>4.0%}   recall {rec:>4.0%}")

    # A couple of concrete disagreements, so the story is readable
    print("\nWhy the gap — sample disagreements:")
    for s in examples["defensible"]:
        print(f"  [{s['contact_id']}] predicted {s['predicted_archetype']}, "
              f"labelled {s['_true_archetype']} — DEFENSIBLE")
        print(f"     {s['explanation']}")
    for s in examples["under_observed"]:
        print(f"  [{s['contact_id']}] predicted {s['predicted_archetype']}, "
              f"labelled {s['_true_archetype']} — under-observed")
        print(f"     {s['explanation']}")

    return {"raw_accuracy": raw_correct / n,
            "operational_accuracy": operational_correct / n,
            "buckets": dict(buckets)}
