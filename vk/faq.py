"""Search the public FAQ and bind each answer to current, visible evidence."""

import json
import re
from dataclasses import dataclass
from difflib import get_close_matches
from functools import lru_cache

from vk import DATA
from vk.corpus import Passage, visible
from vk.search import rewrite

FILE = DATA / "policies" / "faqs.json"

# Preserve amounts, negation, classes and other qualifiers. A vague resemblance
# is suitable for suggestions, but never enough to return an answer.
FILLER = set(
    """
a an the i me my our your we you vk it its this there that about for on
hi hello hey may can could do did does would will is are am have has get how when what which
should where to from in of per at with if be by please tell help us and or
need needs required require rent renting rented rental rentals vehicle vehicles
car cars much many allowed allow possible policy policies some any use using
accept accepted offer offered provide available give want like also know
""".split()
)
GROUPS = """
pet pets dog dogs puppy cat cats
bring take travel
another additional extra second
driver drivers
license licence licenses licences
documents document paperwork id identification
requirements requirement eligibility eligible
minimum youngest
age ages old
class classes type types category categories kind kinds
rate rates price prices pricing
deposit deposits hold holds
refund refunded
receipt receipts invoice invoices
find locate obtain request download print retrieve email send
cancel cancellation cancellations canceled cancelled cancelling canceling
modify change update reschedule
extend extension extending
reservation reservations booking bookings
pay payment payments paying
fee fees charges charge
card cards
return returns returning returned
late overdue
location locations branch branches
oneway
fuel gas gasoline refuel refueling refill
seat seats
insurance coverage
roadside breakdown
mileage miles mile
toll tolls
ticket tickets
smoke smoking
vape vaping
key keys
lost lose missing
delay delayed
discount discounts
hybrid hybrids
electric ev
"""
SYN = {word: line.split()[0] for line in GROUPS.splitlines() for word in line.split()}
PHRASES = [
    (r"\b(?:i'm|i'd|i've|what's|whats|what is|how do i)\b", " "),
    (r"\b(?:don't|can't|cannot|doesn't|without)\b", "without"),
    (r"\b(?:o'?hare|ord)\b", "ohare"),
    (r"\b(?:pick[ -]?up|collect)\b", "pickup"),
    (r"\b(?:drop[ -]?off)\b", "return"),
    (r"\bone[ -]way\b", "oneway"),
    (r"\bsecurity deposit\b", "deposit"),
    (r"\b(?:drivers?|driver's) licen[sc]e\b", "license"),
    (r"\b(?:book|reserve|make a reservation)\b", "reservation"),
    (r"\b(?:bring|take|travel with) (?:a |my |the )?(?:dogs?|cats?|pets?)\b", "pet"),
    (r"\b(?:insurance coverage|rental insurance)\b", "insurance"),
    (
        r"\b(?:add|include) (?:a |an )?(?:second |another |additional |extra )?driver\b",
        "additional driver",
    ),
]


def keywords(text):
    text = rewrite(text)
    for pattern, replacement in PHRASES:
        text = re.sub(pattern, replacement, text)
    return frozenset(
        SYN.get(w, w) for w in re.findall(r"[a-z0-9]+", text) if w not in FILLER
    )


def normalized(text):
    return " ".join(re.findall(r"[a-z0-9]+", rewrite(text)))


@dataclass(frozen=True)
class FAQ:
    topic: str
    question: str
    popular: bool
    aliases: tuple[str, ...]
    location: str
    evidence: tuple[tuple[Passage, str], ...]
    signatures: tuple[frozenset[str], ...]

    def available(self, location):
        return self.location in ("All", location)


@lru_cache(maxsize=4)
def catalog(docs, revision):
    # Standalone entries are specific to the bundled VK collection.
    if not any(p.id == "eligibility" and p.file == "eligibility.md" for p in docs):
        return ()
    items = []
    for page, row in enumerate(json.loads(FILE.read_text(encoding="utf8")), 1):
        topic, question = row["topic"], row["question"]
        location = row.get("location", "All")
        evidence = []
        if "answer" in row:
            passage = Passage(
                "faq",
                "VK rental FAQ",
                FILE.name,
                "customer",
                "faq",
                location,
                1,
                page,
                question,
                row["answer"],
            )
            evidence.append((passage, passage.body))
        else:
            # A changed policy invalidates stale FAQ text. Never use an FAQ to
            # bypass a restricted document, even when an employee is signed in.
            for ref in row["sources"]:
                match = next(
                    (
                        p
                        for p in docs
                        if p.id == ref["id"]
                        and p.page == ref["page"]
                        and visible(p, "customer", location)
                        and ref["quote"] in p.body
                    ),
                    None,
                )
                if not match:
                    evidence = []
                    break
                evidence.append((match, ref["quote"]))
        if evidence:
            forms = (question, *row["aliases"])
            items.append(
                FAQ(
                    topic,
                    question,
                    row.get("popular", False),
                    tuple(normalized(s) for s in forms),
                    location,
                    tuple(evidence),
                    tuple(keywords(s) for s in forms),
                )
            )
    return tuple(items)


def load_faqs(docs):
    return catalog(tuple(docs), FILE.stat().st_mtime_ns)


def match_faq(text, items, location):
    if location == "All" and re.search(r"\b(?:o[' ]?hare|ord)\b", rewrite(text)):
        location = "O'Hare"
    if location == "O'Hare" and keywords(text) in (
        {"return", "afterhours"},
        {"afterhours"},
    ):
        text += " at O'Hare"
    candidates = [item for item in items if item.available(location)]
    literal = normalized(text)
    for item in candidates:
        if literal in item.aliases:
            return item
    words = keywords(text)
    if not words or (
        len(words) == 1
        and words
        & {
            "cost",
            "day",
            "fee",
            "online",
            "who",
            "pick",
            "choose",
            "options",
            "needed",
            "rules",
            "process",
            "bring",
            "18",
        }
    ):
        return None
    known = set().union(*(sig for item in candidates for sig in item.signatures))
    fixed = set()
    for word in words:
        if word not in known and len(word) >= 6 and word.isalpha():
            similar = get_close_matches(word, sorted(known), n=2, cutoff=0.85)
            if len(similar) == 1:
                word = similar[0]
        fixed.add(word)
    matches = [item for item in candidates if fixed in item.signatures]
    return matches[0] if len(matches) == 1 else None


def suggestions(text, items, location, limit=3):
    words = keywords(text)
    if not words:
        return []
    ranked = []
    for item in items:
        if not item.available(location):
            continue
        score = max(
            len(words & s) / len(words | s) for s in item.signatures if words or s
        )
        if score:
            ranked.append((score, item.question))
    return [q for _, q in sorted(ranked, reverse=True)[:limit]]


def browse(items, location, topic, text):
    rows = [
        item
        for item in items
        if (location == "All" or item.available(location))
        and (topic == "All topics" or topic == item.topic)
    ]
    query = normalized(text)
    if not query:
        return [row.question for row in rows]
    hits = [row.question for row in rows if any(query in form for form in row.aliases)]
    return hits or suggestions(text, rows, location, limit=8)
