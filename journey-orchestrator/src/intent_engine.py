"""
intent_engine.py  —  Station 2  (the brain)
============================================
Reads a contact's OBSERVED behaviour and produces the business-facing fields a
marketing or sales team can act on:

  intent_score          0-100, how strong the buying intent looks
  journey_stage         Awareness | Research | Evaluation | Sales-ready | Not relevant
  predicted_archetype   active_buyer | researcher | tire_kicker | non_buyer
  application_interest   which Lighthouse application they engage with
  explanation           one plain-English sentence: why this classification
  next_best_action      the recommended move

IMPORTANT — this engine is deliberately INDEPENDENT of how the synthetic data
was generated. It never looks at the generator's archetype-to-signal mapping. It
reasons only from the catalog's intent weights and journey stages. That keeps the
later validation honest: agreement is earned, and the disagreements are
informative rather than circular.
"""

from collections import Counter

from signals_catalog import SIGNAL_CATALOG

HAND_RAISERS = {"demo_request", "quote_request", "contacted_sales"}

# Catalog stages -> the business-facing journey labels the team uses.
STAGE_LABEL = {
    "decision": "Sales-ready",
    "evaluation": "Evaluation",
    "consideration": "Research",
    "awareness": "Awareness",
}

# Plain-English phrasing for the explanation sentence.
SIGNAL_PHRASE = {
    "demo_request": "requested a demo",
    "quote_request": "requested a quote",
    "contacted_sales": "contacted sales directly",
    "regulatory_content_view": "viewed regulatory/compliance content",
    "application_note_download": "downloaded an application note",
    "case_study_view": "read a case study",
    "technical_article_view": "read a technical article",
    "product_page_repeat_visit": "revisited a product page",
    "webinar_attended": "attended a webinar",
    "whitepaper_download": "downloaded a whitepaper",
    "product_video_view": "watched a product video",
    "newsletter_subscribe": "subscribed to the newsletter",
    "newsletter_open": "opened newsletters",
    "blog_visit": "visited the blog",
    "social_engagement": "engaged on social",
}


def _weight(signal_name: str) -> int:
    return SIGNAL_CATALOG[signal_name].intent_weight


def compute_intent_score(events) -> int:
    """0-100. Driven by the strongest signal (furthest funnel step = best
    evidence of intent), plus a modest bonus for breadth of serious engagement."""
    if not events:
        return 0
    peak = max(_weight(e["signal"]) for e in events) * 10          # 0..100
    strong = {e["signal"] for e in events if _weight(e["signal"]) >= 5}
    breadth_bonus = min(20, 4 * len(strong))
    return min(100, peak + breadth_bonus)


def infer_journey_stage(events) -> str:
    """Deepest funnel stage the behaviour reaches. 'Not relevant' is reserved for
    contacts that never got past a shallow awareness touch."""
    if not events:
        return "Not relevant"
    stages = {SIGNAL_CATALOG[e["signal"]].stage for e in events}
    if "decision" in stages:
        return "Sales-ready"
    if "evaluation" in stages:
        return "Evaluation"
    if "consideration" in stages:
        return "Research"
    # awareness only: distinguish an engaged early contact from pure noise
    opted_in = any(e["signal"] == "newsletter_subscribe" for e in events)
    return "Awareness" if (len(events) >= 3 or opted_in) else "Not relevant"


def predict_archetype(score: int, stage: str) -> str:
    """Predict buying posture from OBSERVED behaviour only (score + stage).
    Never uses the generator's archetype definitions."""
    if stage == "Sales-ready" or score >= 85:
        return "active_buyer"
    if stage in ("Evaluation", "Research") and score >= 45:
        return "researcher"
    if score >= 15:
        return "tire_kicker"
    return "non_buyer"


def infer_application_interest(events) -> str:
    """The application the contact engages with most across content events."""
    apps = [e["application"] for e in events if e.get("application")]
    if not apps:
        return "General/Unknown"
    return Counter(apps).most_common(1)[0][0]


def build_explanation(events, stage: str) -> str:
    """One human-readable sentence citing the contact's strongest behaviours."""
    lead = {
        "Sales-ready": "Strong buying intent",
        "Evaluation": "Active evaluation",
        "Research": "Early research interest",
        "Awareness": "Low-intent awareness",
        "Not relevant": "Minimal engagement",
    }[stage]
    if not events:
        return f"{lead}: no meaningful activity in the observation window."

    # Distinct behaviours, strongest first, up to four.
    seen, phrases = set(), []
    for e in sorted(events, key=lambda e: -_weight(e["signal"])):
        if e["signal"] not in seen:
            seen.add(e["signal"])
            phrases.append(SIGNAL_PHRASE[e["signal"]])
    top = phrases[:4]
    if len(top) == 1:
        behaviours = top[0]
    else:
        behaviours = ", ".join(top[:-1]) + ", and " + top[-1]
    return f"{lead}: within the observation window this contact {behaviours}."


def recommend_action(stage: str, events, application: str) -> str:
    """The next-best-action, from the team's playbook."""
    signals = {e["signal"] for e in events}
    if stage == "Sales-ready":
        return "Send to sales"
    if stage == "Evaluation":
        # A regulated application with no compliance content seen yet: lead with it.
        if application in ("CCI", "Media Fill") and "regulatory_content_view" not in signals:
            return "Send regulatory content"
        if "case_study_view" not in signals:
            return "Send case study"
        return "Invite to workshop"
    if stage == "Research":
        return "Invite to workshop"
    if stage == "Awareness":
        return "Continue nurture"
    return "Suppress from sales outreach"  # Not relevant


def score_contact(contact: dict) -> dict:
    """Enrich one contact with all business-facing fields."""
    events = contact["events"]
    score = compute_intent_score(events)
    stage = infer_journey_stage(events)
    return {
        "contact_id": contact["contact_id"],
        "region": contact["region"],
        "role": contact["role"],
        "intent_score": score,
        "journey_stage": stage,
        "predicted_archetype": predict_archetype(score, stage),
        "application_interest": infer_application_interest(events),
        "next_best_action": recommend_action(stage, events, infer_application_interest(events)),
        "explanation": build_explanation(events, stage),
        # ground truth carried along only for the validation step:
        "_true_archetype": contact["_true_archetype"],
        "_true_application": contact["_true_application"],
    }


if __name__ == "__main__":
    import json
    from pathlib import Path

    data = Path(__file__).resolve().parent.parent / "data" / "events.json"
    contacts = json.loads(data.read_text())
    scored = [score_contact(c) for c in contacts]

    # Show two contrasting contacts end-to-end.
    for target in ("active_buyer", "tire_kicker"):
        c = next(s for s in scored if s["_true_archetype"] == target)
        print(f"\n=== {c['contact_id']}  (true: {c['_true_archetype']}) ===")
        print(f"  intent_score        {c['intent_score']}")
        print(f"  journey_stage       {c['journey_stage']}")
        print(f"  predicted_archetype {c['predicted_archetype']}")
        print(f"  application_interest {c['application_interest']}")
        print(f"  next_best_action    {c['next_best_action']}")
        print(f"  explanation         {c['explanation']}")
