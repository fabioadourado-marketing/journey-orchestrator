"""
generate_events.py  —  Station 1b
=================================
Generates synthetic contacts and their multi-channel behavioral event streams,
drawn from the signal catalog.

Why synthetic: real Lighthouse contact data is confidential; the engine must be
demonstrable on shareable data.

Two hidden ground-truth fields are stored on each contact and NEVER shown to the
inference engine:
  _true_archetype     — the contact's real buying posture
  _true_application    — the product area they actually care about
They exist only so the engine's predictions can be scored against a known answer.
"""

import json
import random
from pathlib import Path
from collections import Counter

from signals_catalog import SIGNAL_CATALOG

random.seed(42)  # reproducible synthetic data

WINDOW_DAYS = 90

REGIONS = ["EMEA", "US", "APAC"]
ROLES = ["QA/QC Manager", "Validation Engineer", "Lab Manager",
         "Process Engineer", "Procurement", "R&D Scientist"]
COMPANY_TYPES = ["Pharma Manufacturer", "CDMO", "Biotech", "Contract Lab"]

# Lighthouse application areas. Content-type events get tagged with one of these,
# so the engine can later infer what a contact is interested in — the same way a
# marketing-automation platform maps content/campaigns to product lines.
REAL_APPLICATIONS = ["CCI", "Moisture", "Oxygen",
                     "Water Activity", "Media Fill", "Analytical Services"]

# Only content-type signals reveal an application. Newsletters, blog, social and
# hand-raisers are application-agnostic here (the topic surfaces in the sales
# conversation, not the click).
APP_SPECIFIC = {"regulatory_content_view", "application_note_download",
                "case_study_view", "technical_article_view",
                "product_page_repeat_visit", "product_video_view",
                "webinar_attended", "whitepaper_download"}

# Real behaviour is messy. A share of every contact's events are OFF-PATTERN:
# a researcher who fires a quote request out of curiosity, an active buyer who
# goes quiet, a tire-kicker who downloads a technical note. This noise is
# deliberate — without it, validating against the archetype would be circular
# (the engine would just invert a clean generator). The noise is what makes the
# raw-vs-operational accuracy gap meaningful.
NOISE_RATE = 0.15
ALL_SIGNALS = list(SIGNAL_CATALOG.keys())

ARCHETYPES = {
    "active_buyer": {
        "share": 0.10,
        "signals": ["regulatory_content_view", "application_note_download",
                    "case_study_view", "product_page_repeat_visit",
                    "webinar_attended", "demo_request", "quote_request",
                    "contacted_sales"],
        "event_range": (6, 12),
    },
    "researcher": {
        "share": 0.30,
        "signals": ["whitepaper_download", "webinar_attended",
                    "technical_article_view", "application_note_download",
                    "product_video_view", "case_study_view",
                    "newsletter_subscribe", "newsletter_open"],
        "event_range": (4, 9),
    },
    "tire_kicker": {
        "share": 0.35,
        "signals": ["blog_visit", "newsletter_open", "newsletter_subscribe",
                    "social_engagement", "product_video_view",
                    "whitepaper_download"],
        "event_range": (3, 8),
    },
    "non_buyer": {
        "share": 0.25,
        "signals": ["blog_visit", "social_engagement", "newsletter_open"],
        "event_range": (1, 4),
    },
}


def pick_true_application(archetype_name: str) -> str:
    """In-market contacts have a real focus; noise contacts often don't."""
    if archetype_name in ("active_buyer", "researcher"):
        return random.choice(REAL_APPLICATIONS)
    if archetype_name == "tire_kicker":
        return random.choice(REAL_APPLICATIONS + ["General/Unknown"] * 2)
    return "General/Unknown"


def tag_application(signal_name: str, true_app: str):
    """Tag a content event with an application. 80% aligned with the contact's
    true focus, 20% adjacent-topic noise (people browse around)."""
    if signal_name not in APP_SPECIFIC:
        return None
    if true_app == "General/Unknown":
        return random.choice(REAL_APPLICATIONS)  # scattered, no real focus
    return true_app if random.random() < 0.8 else random.choice(REAL_APPLICATIONS)


def make_contact(contact_id: str, archetype_name: str) -> dict:
    arch = ARCHETYPES[archetype_name]
    true_app = pick_true_application(archetype_name)
    n_events = random.randint(*arch["event_range"])

    events = []
    for _ in range(n_events):
        if random.random() < NOISE_RATE:
            signal_name = random.choice(ALL_SIGNALS)     # off-pattern real-world noise
        else:
            signal_name = random.choice(arch["signals"])  # on-pattern for this archetype
        events.append({
            "day": random.randint(0, WINDOW_DAYS),
            "signal": signal_name,
            "channel": SIGNAL_CATALOG[signal_name].channel,
            "application": tag_application(signal_name, true_app),
        })
    events.sort(key=lambda e: e["day"])

    return {
        "contact_id": contact_id,
        "company_type": random.choice(COMPANY_TYPES),
        "region": random.choice(REGIONS),
        "role": random.choice(ROLES),
        "_true_archetype": archetype_name,      # HIDDEN ground truth
        "_true_application": true_app,          # HIDDEN ground truth
        "events": events,
    }


def generate(n: int = 200) -> list:
    contacts, cid = [], 1000
    for name, spec in ARCHETYPES.items():
        for _ in range(round(n * spec["share"])):
            contacts.append(make_contact(f"C{cid}", name))
            cid += 1
    random.shuffle(contacts)
    return contacts


if __name__ == "__main__":
    contacts = generate(200)
    out = Path(__file__).resolve().parent.parent / "data" / "events.json"
    out.write_text(json.dumps(contacts, indent=2))

    dist = Counter(c["_true_archetype"] for c in contacts)
    print(f"Generated {len(contacts)} contacts, "
          f"{sum(len(c['events']) for c in contacts)} events")
    for name, count in dist.most_common():
        print(f"  {name:<14} {count:>3}")
