"""What the agents know about typical directory-site work: how to spot a request, and roughly how long it takes.

`config_hours` is the time when the product already has a setting for it (checked with the Knowledge Brain).
`custom_hours` is the time to build it as new code. Hours are first guesses for a small agency and are meant to be tuned.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    key: str
    title: str
    keywords: tuple[str, ...]
    custom_hours: float
    config_hours: float | None = None  # None = no product setting can do this
    brain_question: str = ""
    # Words that must appear in the Brain's source title for the match to count.
    source_words: tuple[str, ...] = ()


CATALOGUE: tuple[Feature, ...] = (
    Feature("payments", "Online payments (card gateway)", ("stripe", "paypal", "pay online", "payment gateway", "take payments", "card payments"),
            12, 3, "How do I set up a payment gateway?", ("payment",)),
    Feature("membership_plans", "Membership plans / tiers", ("membership plan", "membership tier", "tiers", "gold plan", "silver plan", "paid plans", "free plan"),
            10, 4, "How do I create membership plans?", ("plan",)),
    Feature("member_import", "Import existing listings from a spreadsheet", ("spreadsheet", "csv", "import", "excel"),
            10, 3, "How do I import members via CSV file?", ("import",)),
    Feature("search_filters", "Search with filters", ("search", "filter"), 14, None),
    Feature("map_search", "Map view of listings", ("map",), 16, None),
    Feature("reviews", "Member reviews and ratings", ("review", "rating", "stars"),
            12, 2, "How do I approve member reviews?", ("review",)),
    Feature("members_only", "Members-only content", ("members only", "members-only", "only for members", "logged in"),
            8, 2, "How do I make members-only content?", ("members-only", "members only")),
    Feature("email_campaign", "Email newsletter to members", ("newsletter", "mass email", "email campaign", "email all members"),
            12, 3, "Can I send a mass email campaign?", ("email",)),
    Feature("analytics", "Google Analytics tracking", ("analytics", "tracking code"),
            3, 1, "How do I install Google Analytics tracking code?", ("analytics",)),
    Feature("redirects", "Redirect old website links", ("redirect", "old links", "old urls", "old website links"),
            6, 2, "How do I set up 301 redirects?", ("redirect",)),
    Feature("ssl", "Secure site (HTTPS)", ("https", "ssl", "padlock"), 3, 1, "How do I turn on SSL HTTPS?", ("ssl",)),
    Feature("coming_soon", "Coming-soon page before launch", ("coming soon", "launch page", "splash page"),
            3, 1, "How do I activate a coming soon page?", ("coming soon",)),
    Feature("subdomain", "Connect a subdomain", ("subdomain",), 3, 1, "How do I connect a subdomain?", ("subdomain",)),
    Feature("design_refresh", "Homepage and design refresh", ("design", "look modern", "homepage", "branding", "colours", "colors"), 16, None),
    Feature("multilingual", "Second language (Spanish)", ("spanish", "second language", "translate", "bilingual"), 14, None),
    Feature("event_booking", "Event / webinar booking", ("event", "webinar", "booking"), 24, None),
    Feature("job_board", "Job board", ("job board", "job listings", "post jobs"), 30, None),
    Feature("crm_integration", "CRM integration", ("crm", "hubspot", "salesforce", "zapier"), 12, None),
    Feature("mobile_app", "Native mobile app", ("mobile app", "app store", "play store"), 120, None),
)

BY_KEY = {f.key: f for f in CATALOGUE}

# Words that make a request too loose to estimate; the clarifier asks about them.
VAGUE = {
    "better": "What does 'better' mean here: faster, more filters, or more accurate results?",
    "modern": "Can you share two or three websites whose look you like?",
    "nice": "What would make it 'nice' for your members: look, speed, or fewer steps?",
    "easy": "Who must find it easy (members, visitors or your staff), and what do they struggle with today?",
    "fast": "Is 'fast' about page speed, or about how quickly the project is delivered?",
    "some": "Roughly how many do you mean?",
    "soon": "What is the exact launch date, and is it fixed?",
    "cheap": "What budget range should we plan for?",
}
