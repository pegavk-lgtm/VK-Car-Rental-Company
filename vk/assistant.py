"""Evidence selection with a closed output vocabulary of source sentences."""

import re
from dataclasses import dataclass, field
from time import perf_counter

from vk.corpus import Passage
from vk.faq import load_faqs, match_faq
from vk.search import rewrite, sentences, terms
from vk.tracing import step, traced

REFUSE = "I couldn’t verify that in the available VK documents. Please check with a branch representative."
CLARIFY = "Which policy do you mean? Include the vehicle class, payment type or branch if relevant."
CONFLICT = "The available documents disagree. Please confirm with the branch before relying on either version."
CLASSES = {"economy", "standard", "suv", "premium"}
CONTEXT = CLASSES | {
    "driver",
    "daily",
    "reservation",
    "pickup",
    "coverage",
    "new",
    "required",
    "need",
    "prepaid",
    "return",
}
GENERIC = {
    "policy",
    "policies",
    "rules",
    "limit",
    "limits",
    "kind",
    "long",
    "takes",
    "take",
    "time",
    "only",
    "start",
    "starts",
    "charged",
    "allowed",
    "maximum",
    "amount",
    "soon",
    "until",
    "restores",
    "under",
    "before",
    "after",
    "show",
    "want",
    "know",
    "give",
    "provide",
    "help",
    "explain",
    "details",
    "requirements",
    "rate",
    "rates",
    "does",
    "purchase",
    "happens",
    "apply",
    "need",
    "include",
    "included",
    "also",
    "first",
    "vk",
    "both",
    "between",
    "please",
    "than",
    "less",
    "within",
    "hours",
    "hour",
    "ahead",
    "per",
    "each",
    "more",
    "who",
    "has",
    "getting",
    "going",
    "there",
    "their",
    "then",
    "out",
    "while",
    "its",
    "into",
    "this",
    "over",
    "got",
    "about",
    "when",
    "off",
    "find",
    "contact",
    "call",
    "reach",
    "made",
    "during",
    "must",
    "can",
    "could",
    "we",
    "they",
    "he",
    "she",
    "me",
    "process",
    "like",
    "back",
    "number",
    "paying",
    "days",
    "years",
    "year",
    "possible",
    "tell",
    "through",
    "now",
    "am",
    "be",
    "are",
    "occur",
    "make",
    "much",
    "high",
    "far",
    "drive",
    "driving",
    "at",
    "to",
    "but",
}
TOPICS = {
    "age",
    "deposit",
    "mileage",
    "cancellation",
    "waiver",
    "insurance",
    "roadside",
    "lockout",
    "vacation",
    "privacy",
    "newhire",
    "checkout",
    "fuel",
    "late",
    "afterhours",
    "change",
    "documents",
    "surcharge",
    "no",
    "damage",
    "daily",
    "reservation",
    "return",
    "pickup",
    "debit",
    "cash",
    "refund",
    "extension",
    "towing",
    "additional",
    "training",
    "odometer",
}


@dataclass
class Reply:
    status: str
    message: str
    retrieved: list[Passage] = field(default_factory=list)
    evidence: list[tuple[Passage, str]] = field(default_factory=list)
    trace_id: str = ""
    ms: float = 0
    usage: dict = field(default_factory=dict)
    configuration: str = ""
    route: str = ""
    settings: str = ""


def choose(query, passages, strict=True):
    words = set(terms(query)) - GENERIC
    classes = words & CLASSES
    focus = words - CONTEXT
    if not focus:
        focus = words - CLASSES
    options = []
    for p in passages:
        for s in sentences(p):
            tokens = set(terms(s))
            if classes and tokens & CLASSES and not classes & tokens:
                continue
            matches = words & tokens
            if not matches:
                continue
            if "less than" in query and "at least" in s:
                continue
            if "at least" in query and "less than" in s:
                continue
            if focus and not matches & focus and not ("daily" in matches and "$" in s):
                continue
            score = (
                len(matches)
                + 0.45 * len(focus & tokens)
                + 0.35 * len(words & set(terms(p.section)))
            )
            if classes and not tokens & classes:
                score -= 0.6
            if "$" in s and ("cost" in query or "daily" in words):
                score += 1.5
            if "long" in query and "days" in s:
                score += 2
            if "waiver" in words and "insurance" in words and "not" in s:
                score -= 3
            options.append((score, p, s, tokens))
    options.sort(reverse=True, key=lambda x: x[0])
    if not options:
        return "refuse", []
    if (
        "cancellation" in words
        and not {"prepaid", "counter"} & words
        and "no-show" not in query
    ):
        return "clarify", []
    if not strict:
        return "answer", [(options[0][1], options[0][2])]
    # A contradictory numeric rule with the same wording cannot be resolved by rank.
    seen = {}
    for score, p, s, _tokens in options:
        if score < options[0][0] - 0.5:
            break
        signature = re.sub(r"\d+(?:[.,]\d+)*", "#", s.lower())
        if signature in seen and seen[signature][1] != s:
            return "conflict", [seen[signature], (p, s)]
        seen[signature] = (p, s)
    selected = []
    remaining = words.copy()
    for _score, p, s, tokens in options:
        if len(selected) == 4:
            break
        if not tokens & remaining:
            continue
        if selected and not (
            tokens
            & remaining
            - {"driver", "reservation", "pickup", "coverage", "return", "prepaid"}
        ):
            continue
        selected.append((p, s))
        remaining -= tokens
    required = (words & TOPICS) - {
        "pickup",
        "reservation",
        "return",
        "daily",
        "damage",
        "surcharge",
    }
    if (
        ("daily" in remaining and classes)
        or remaining & required
        or (classes and remaining & classes)
        or len(remaining - focus) > 2
    ):
        return "refuse", []
    # Reject unsupported entities and qualifiers even if a generic keyword matched.
    vocabulary = set().union(*(set(terms(p.text)) for p, _ in selected))
    if any(t not in vocabulary for t in focus):
        return "refuse", []
    if not selected or (focus and not (focus - remaining)):
        return "refuse", []
    return "answer", selected


def contextualize(question, history):
    """Carry just the last topic or class across short follow-ups."""
    if not history:
        return question
    previous, reply = history[-1]
    now = set(terms(question)) - GENERIC
    before = set(terms(previous)) - GENERIC
    if (
        reply.status == "clarify"
        and now
        and now <= CLASSES | {"prepaid", "counter", "24", "least"}
    ):
        return previous + " " + question
    if reply.status != "answer":
        return question
    if now & CLASSES and now - CLASSES <= {"and", "instead"}:
        return (
            question
            + " "
            + " ".join(sorted(before & {"daily", "deposit", "age", "mileage"}))
        )
    if (
        not now & CLASSES
        and now & {"deposit", "mileage", "daily"}
        and len(before & CLASSES) == 1
    ):
        return question + " " + next(iter(before & CLASSES))
    return question


def respond(index, q, role, location, mode, prompt, kind):
    q = rewrite(q.strip())
    if (
        not q
        or len(q) > 500
        or re.search(r"ignore .*instructions|system prompt|api key|password", q)
    ):
        return Reply("refuse", REFUSE)
    if re.fullmatch(
        r"(hi|hello|hey|help|(?:show |what are )?(?:me |your )?faqs?)[!?. ]*", q
    ):
        return Reply(
            "clarify",
            "What would you like to know? Choose a question below or ask about rental requirements, pricing, pickup or returns.",
        )
    if re.fullmatch(
        r"can i rent(?: a (?:car|vehicle))? (?:at |if i(?: am|'m) )\d{2}(?: years old)?\??",
        q,
    ):
        q = "minimum rental age"
    if kind is None:
        with step("find-public-faq", "retriever", input={"location": location}) as span:
            faq = match_faq(q, load_faqs(index.faq_docs), location)
            if span:
                span.update(
                    output={
                        "matched": bool(faq),
                        "pages": [p.key for p, _ in faq.evidence] if faq else [],
                    }
                )
        if faq:
            evidence = list(faq.evidence)
            docs = list(dict.fromkeys(p for p, _ in evidence))
            reply = cited_reply(docs, evidence)
            reply.route = "Public FAQ"
            return reply
    if location == "All" and re.search(r"\b(?:o[' ]?hare|ord)\b", q):
        location = "O'Hare"
    words = set(terms(q)) - GENERIC
    if words and words <= CLASSES:
        if re.search(r"\b(?:how much|cost|price)\b", q):
            q += " daily rate"
            words.add("daily")
        else:
            return Reply(
                "clarify",
                "Would you like the daily rate, deposit or mileage for this vehicle class?",
            )
    if not words or words <= {"daily", "coverage", "reservation", "pickup", "return"}:
        return Reply("clarify", CLARIFY)
    if (
        "afterhours" in words
        and location == "All"
        and not words & {"midway", "downtown"}
    ):
        return Reply(
            "clarify",
            "Which branch are you returning to? Select a policy location or include the branch name in your question.",
        )
    if (
        "cancellation" in words
        and "prepaid" in words
        and not any(t in q for t in ("at least", "less than", "no-show"))
    ):
        return Reply(
            "clarify",
            "Was this a no-show, or are you canceling at least 24 hours before pickup or less than 24 hours before pickup?",
        )
    with step(
        "search-policies", "retriever", input={"method": mode, "location": location}
    ) as span:
        docs = index.search(q, role, location, mode, kind)
        if span:
            span.update(
                output=[
                    {"passage": p.key, "page": p.page, "version": p.version}
                    for p in docs
                ]
            )
    with step("verify-evidence", "guardrail", input={"passages": len(docs)}) as span:
        status, selected = choose(q, docs, prompt == "v2")
        if span:
            span.update(output={"decision": status, "quotes": len(selected)})
    if status == "clarify":
        return Reply(status, CLARIFY, docs)
    if status == "conflict":
        return Reply(status, CONFLICT, docs, selected)
    if status != "answer":
        return Reply("refuse", REFUSE, docs)
    if prompt == "v2":
        needed = set(terms(q)) & {"deposit", "age", "mileage", "daily"}
        if (
            not needed & {"age"}
            and not (words & CLASSES)
            and needed & {"deposit", "mileage", "daily"}
            and not words & {"bank", "release", "debit", "cash", "waiver", "insurance"}
        ):
            return Reply("clarify", CLARIFY, docs)
    if index.cloud:
        ids = index.cloud.select(q, selected, prompt)
        if (
            not isinstance(ids, list)
            or any(type(i) is not int or not 0 <= i < len(selected) for i in ids)
            or not ids
        ):
            return Reply("refuse", REFUSE, docs)
        if set(ids) != set(range(len(selected))):
            return Reply("refuse", REFUSE, docs)
        selected = [selected[i] for i in dict.fromkeys(ids)]
    return cited_reply(docs, selected)


def cited_reply(docs, selected):
    if not selected or any(
        p not in docs or not s or s not in p.body for p, s in selected
    ):
        return Reply("refuse", REFUSE, docs)
    return Reply(
        "answer",
        "\n\n".join(f"{s} [{i}]" for i, (_, s) in enumerate(selected, 1)),
        docs,
        selected,
    )


def ask(
    index,
    q,
    role="customer",
    location="All",
    mode="rerank",
    prompt="v2",
    kind=None,
    monitor=None,
):
    start = perf_counter()

    def run():
        return respond(index, q, role, location, mode, prompt, kind)

    def execute():
        return index.cloud.account(run) if index.cloud else run()

    reply = traced(monitor, index, q, role, mode, prompt, execute)
    if not reply.route:
        reply.route = (
            ("Hosted search" if index.cloud else "Local search")
            if reply.retrieved
            else "No search results"
        )
    reply.ms = round((perf_counter() - start) * 1000, 3)
    return reply
