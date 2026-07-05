"""
signals_catalog.py
==================
The behavioral signal catalog for the AI Customer Journey Orchestrator.

This is the DOMAIN layer. The engine downstream (journey-state model,
next-best-action recommender, measurement) is industry-agnostic. This file
is the swappable "bit": it encodes how buying behavior actually works in
pharma instrumentation (laser headspace analysis / container closure
integrity for pharmaceutical manufacturers).

The catalog is MULTI-CHANNEL by design, not website-only. Signals are unified
at the contact level across web, email, forms, webinars and social — the same
way a marketing-automation platform (e.g. Pardot) aggregates prospect activity
across channels into one stream. The `channel` field makes this explicit so the
recommender can later be channel-aware (reach a contact where they engage).

Every weight and stage mapping below is a deliberate domain decision, not a
default. The `rationale` field documents WHY, so the logic is defensible in
conversation rather than arbitrary.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    name: str
    channel: str        # web | email | form | webinar | social | sales
    stage: str          # journey stage this behavior most strongly signals
    intent_weight: int  # 1 (low) .. 10 (high): strength of buying intent
    rationale: str      # why this weight, in pharma-instrumentation context


# Journey stages, in funnel order.
STAGES = ["awareness", "consideration", "evaluation", "decision"]

# Channels the system ingests. NOT web-only — this is the full marketing-
# automation behavioral graph, unified per contact.
CHANNELS = ["web", "email", "form", "webinar", "social", "sales"]


SIGNAL_CATALOG = {
    # ---- DECISION / hand-raisers ------------------------------------------
    "demo_request": Signal(
        "demo_request", "form", "decision", 10,
        "Explicit hand-raiser. In a long, technical capex cycle, asking for a "
        "demo means an internal budget conversation has likely begun. Jumps the "
        "queue regardless of prior history.",
    ),
    "quote_request": Signal(
        "quote_request", "form", "decision", 10,
        "Pricing is requested late in regulated-instrument buying because capex "
        "approval is involved. Strongest possible signal.",
    ),
    "contacted_sales": Signal(
        "contacted_sales", "sales", "decision", 9,
        "Self-initiated sales contact: high intent, just below an explicit "
        "demo/quote ask.",
    ),
    # NOTE: deliberately no pricing-page signal. In regulated capex buying, price
    # is not the decision driver (compliance, validation and fit are), and these
    # sites rarely expose browsable pricing. Bottom-funnel intent surfaces as a
    # quote request, captured above — not as price browsing.

    # ---- EVALUATION -------------------------------------------------------
    "regulatory_content_view": Signal(
        "regulatory_content_view", "web", "evaluation", 8,
        "Engaging with USP <1207> / CCI compliance content means the buyer is "
        "under regulatory pressure to solve this. A pharma-specific buying "
        "trigger a generic model would never weight.",
    ),
    "application_note_download": Signal(
        "application_note_download", "form", "evaluation", 6,
        "Method-specific technical notes (CCI, moisture/headspace) are pulled by "
        "people validating fit against their own process.",
    ),
    "case_study_view": Signal(
        "case_study_view", "web", "evaluation", 6,
        "In a validation-driven purchase, a peer case study (method proven at a "
        "comparable manufacturer, passed inspection) is de-risking, not "
        "marketing. Read by buyers building confidence to choose.",
    ),
    "technical_article_view": Signal(
        "technical_article_view", "web", "evaluation", 6,
        "Published/technical method articles are read by buyers seriously "
        "evaluating fit for their own process, not casual visitors. Distinct "
        "from a general blog read (awareness).",
    ),
    "product_page_repeat_visit": Signal(
        "product_page_repeat_visit", "web", "evaluation", 5,
        "Repeat visits to one instrument page indicate shortlisting, not "
        "browsing.",
    ),

    # ---- CONSIDERATION ----------------------------------------------------
    "webinar_attended": Signal(
        "webinar_attended", "webinar", "consideration", 4,
        "Technical webinars draw an audience actively learning the method: "
        "interested, not yet shortlisting a vendor.",
    ),
    "whitepaper_download": Signal(
        "whitepaper_download", "form", "consideration", 3,
        "Educational gated content. Real interest in the problem space, low "
        "vendor intent on its own.",
    ),
    "product_video_view": Signal(
        "product_video_view", "web", "consideration", 3,
        "Watching a method/product video: learning how it works.",
    ),

    # ---- AWARENESS --------------------------------------------------------
    "newsletter_subscribe": Signal(
        "newsletter_subscribe", "form", "awareness", 2,
        "Active opt-in: the contact chose to stay in touch. A slightly stronger "
        "awareness signal than a passive open, but still not buying intent — "
        "nobody buys a capex instrument because they subscribed to a newsletter.",
    ),
    "newsletter_open": Signal(
        "newsletter_open", "email", "awareness", 1,
        "Passive engagement. Keeps a contact warm, says little about active "
        "buying.",
    ),
    "blog_visit": Signal(
        "blog_visit", "web", "awareness", 1,
        "Top-of-funnel discovery, often non-buyers (students, competitors, the "
        "merely curious).",
    ),
    "social_engagement": Signal(
        "social_engagement", "social", "awareness", 1,
        "Brand-level touch. Useful for reach, weak for intent.",
    ),
}


def get_signal(name: str) -> Signal:
    """Look up a single signal by name."""
    return SIGNAL_CATALOG[name]


def all_signals():
    """Return every signal, useful for generation and inspection."""
    return list(SIGNAL_CATALOG.values())


if __name__ == "__main__":
    # Quick inspection: list signals strongest-intent first, with channel.
    for s in sorted(all_signals(), key=lambda x: -x.intent_weight):
        print(f"{s.intent_weight:>2}  {s.channel:<8} {s.stage:<13} {s.name}")
