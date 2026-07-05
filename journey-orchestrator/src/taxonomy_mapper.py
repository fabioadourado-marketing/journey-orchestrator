"""
taxonomy_mapper.py  —  content & campaign taxonomy mapper
=========================================================
The real-data adapter. In the synthetic demo, events already carry an
`application` and map cleanly to a signal. In a real Pardot / Salesforce
implementation they do not: you get raw activity rows (email clicks, form
submits, page views, downloads) whose meaning is buried in campaign names,
asset names, form names, URLs and email subjects.

This module standardises a raw activity record into the enriched event the
engine consumes:

    raw {activity_type, campaign_name, asset_name, form_name, url, subject}
      -> {signal, channel, stage, intent_weight, application}

Design notes:
- Application is inferred from FREE TEXT via a keyword map, checking the most
  reliable fields first (campaign > asset > form > url > subject).
- Channel, stage and intent_weight are NOT redefined here — they are pulled from
  signals_catalog, the single source of truth. This module only decides *which*
  signal a raw row represents.
"""

import re

from signals_catalog import SIGNAL_CATALOG

# ---------------------------------------------------------------------------
# 1) Application keyword map
# ---------------------------------------------------------------------------
# Checked in this order; first application with a keyword hit wins. Multi-word
# phrases and short tokens ("aw", "o2", "aps") are matched on WORD BOUNDARIES,
# so "aw" does not fire inside "software" and "aps" does not fire inside "apps".
APPLICATION_KEYWORDS = {
    "CCI": ["cci", "ccit", "container closure", "container integrity",
            "usp 1207", "usp 382", "annex 1", "autoinjector"],
    "Media Fill": ["media fill", "aseptic process simulation", "aps"],
    "Moisture": ["moisture", "residual moisture", "headspace moisture"],
    "Water Activity": ["water activity", "aw"],
    "Oxygen": ["oxygen", "o2", "headspace oxygen"],
    "Analytical Services": ["analytical services", "gmp lab", "batch release",
                            "stability testing"],
}

# Fields to inspect for application, most reliable first.
APPLICATION_FIELDS = ["campaign_name", "asset_name", "form_name", "url", "subject"]


def infer_application_from_text(text):
    """Return the first application whose keyword appears in `text`, else None."""
    if not text:
        return None
    t = text.lower()
    for application, keywords in APPLICATION_KEYWORDS.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", t):
                return application
    return None


def infer_application(raw_event):
    """Check the application fields in priority order; fall back to General/Unknown."""
    for field in APPLICATION_FIELDS:
        application = infer_application_from_text(raw_event.get(field))
        if application:
            return application
    return "General/Unknown"


# ---------------------------------------------------------------------------
# 2) Signal resolution: raw activity type -> one of the catalog's 15 signals
# ---------------------------------------------------------------------------
def _content_signal(text, default):
    if "application note" in text:
        return "application_note_download"
    if "case study" in text:
        return "case_study_view"
    if any(k in text for k in ("regulator", "usp", "annex", "compliance")):
        return "regulatory_content_view"
    if any(k in text for k in ("whitepaper", "white paper", "guide")):
        return "whitepaper_download"
    return default


def _form_signal(text):
    if "demo" in text:
        return "demo_request"
    if any(k in text for k in ("quote", "pricing", "rfq")):
        return "quote_request"
    if any(k in text for k in ("contact sales", "talk to", "contact us")):
        return "contacted_sales"
    if any(k in text for k in ("subscribe", "newsletter")):
        return "newsletter_subscribe"
    if "application note" in text:
        return "application_note_download"
    return "whitepaper_download"  # a generic gated form = content download


def _page_signal(text):
    if any(k in text for k in ("/product", "/instrument")):
        return "product_page_repeat_visit"
    if "case-stud" in text or "case study" in text:
        return "case_study_view"
    if any(k in text for k in ("regulator", "usp", "annex", "compliance")):
        return "regulatory_content_view"
    if any(k in text for k in ("/article", "/technical", "/resource")):
        return "technical_article_view"
    return "blog_visit"


def resolve_signal(raw_event):
    """Map a raw activity row to the catalog signal it best represents."""
    at = (raw_event.get("activity_type") or "").lower()
    text = " ".join(filter(None, [
        raw_event.get("form_name"), raw_event.get("asset_name"),
        raw_event.get("url"), raw_event.get("subject"),
        raw_event.get("campaign_name"),
    ])).lower()

    if at in ("webinar_attended", "webinar_registration"):
        return "webinar_attended"
    if at == "video_view":
        return "product_video_view"
    if at in ("social_click", "social_engagement"):
        return "social_engagement"
    if at == "file_download":
        return _content_signal(text, default="whitepaper_download")
    if at == "form_submit":
        return _form_signal(text)
    if at == "page_view":
        return _page_signal(text)
    # email_open / email_click: this is EMAIL ENGAGEMENT, not attendance or
    # download. We deliberately do NOT promote a click on a webinar-invite email
    # into a webinar attendance — attendance is a separate, confirmed activity.
    if at in ("email_open", "email_click"):
        return "newsletter_open"
    return "newsletter_open"  # conservative low-intent fallback


# ---------------------------------------------------------------------------
# 3) Public entry point
# ---------------------------------------------------------------------------
def map_raw_event(raw_event):
    """Standardise one raw activity record into an enriched behavioral event."""
    signal = resolve_signal(raw_event)
    sig = SIGNAL_CATALOG[signal]
    return {
        "signal": signal,
        "channel": sig.channel,
        "stage": sig.stage,
        "intent_weight": sig.intent_weight,
        "application": infer_application(raw_event),
    }


if __name__ == "__main__":
    demo_events = [
        {  # the brief's example: a click on a CCI webinar-invite email
            "activity_type": "email_click",
            "subject": "Webinar: Direct CCI Testing of Fully Assembled Autoinjectors",
            "campaign_name": "2026_Lighthouse_Talk_CCIT_Autoinjectors",
            "url": None,
        },
        {  # gated download of a moisture application note
            "activity_type": "file_download",
            "asset_name": "Residual Moisture in Lyophilized Vials - Application Note",
            "campaign_name": "2026_Content_Moisture",
        },
        {  # a demo request form on a CCI landing page
            "activity_type": "form_submit",
            "form_name": "Request a Demo - Container Closure Integrity",
            "url": "https://lighthouse.com/cci/request-demo",
        },
        {  # a page view on a regulatory resource (Annex 1)
            "activity_type": "page_view",
            "url": "https://lighthouse.com/resources/annex-1-compliance-guide",
        },
        {  # a page view with no application clue
            "activity_type": "page_view",
            "url": "https://lighthouse.com/blog/company-news",
        },
    ]

    print("RAW  ->  ENRICHED\n" + "=" * 70)
    for raw in demo_events:
        e = map_raw_event(raw)
        cue = raw.get("campaign_name") or raw.get("asset_name") \
            or raw.get("form_name") or raw.get("url")
        print(f"\n{raw['activity_type']:<14} {str(cue)[:46]}")
        print(f"   -> signal={e['signal']}  channel={e['channel']}  "
              f"stage={e['stage']}  weight={e['intent_weight']}  "
              f"application={e['application']}")
