"""
run.py  —  orchestrator
=======================
Runs the whole engine end to end:
  1. generate synthetic contacts + multi-channel events   (Station 1b)
  2. score each contact                                    (Station 2)
  3. write a business-facing CSV a marketing/sales team reads
  4. validate predictions against hidden ground truth      (Station 3)
"""

import csv
import json
from pathlib import Path

from generate_events import generate
from intent_engine import score_contact
from validate import validate

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

CSV_COLUMNS = [
    "contact_id", "region", "role",
    "intent_score", "journey_stage", "predicted_archetype",
    "true_archetype", "application_interest", "true_application",
    "next_best_action", "explanation",
]


def to_row(s: dict) -> dict:
    return {
        "contact_id": s["contact_id"],
        "region": s["region"],
        "role": s["role"],
        "intent_score": s["intent_score"],
        "journey_stage": s["journey_stage"],
        "predicted_archetype": s["predicted_archetype"],
        "true_archetype": s["_true_archetype"],
        "application_interest": s["application_interest"],
        "true_application": s["_true_application"],
        "next_best_action": s["next_best_action"],
        "explanation": s["explanation"],
    }


def main():
    contacts = generate(200)
    (DATA / "events.json").write_text(json.dumps(contacts, indent=2))

    scored = [score_contact(c) for c in contacts]

    # Business output, sorted so the hottest leads are at the top.
    scored_sorted = sorted(scored, key=lambda s: -s["intent_score"])
    out_csv = DATA / "scored_contacts.csv"
    with out_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for s in scored_sorted:
            writer.writerow(to_row(s))
    print(f"Wrote {out_csv.relative_to(ROOT)} "
          f"({len(scored_sorted)} contacts)\n")

    validate(scored, contacts)


if __name__ == "__main__":
    main()
