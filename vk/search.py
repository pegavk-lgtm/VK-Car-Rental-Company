"""Local interpretable domain vectors, BM25 and rank fusion."""

import math
import re
from collections import Counter, defaultdict
from functools import lru_cache

from vk.corpus import visible

STOP = set(
    """a at the an are my do did does how many what whom when where can your to of would is i or for and on with me pay need have there if be will am it by are much that about our you which want from ask tell please vk per rental rent rentals car vehicle in us cost costs charge charges get any day days fee fees should must company""".split()
)
GROUPS = """deposit deposits security hold holds
release releases released restore
age old aged ages
minimum youngest
documents document identification id license bring
pickup picking pick
daily price pricing rate rates priced
mileage miles mile distance
excess extra overage
cancellation cancel cancellations canceled cancelling canceling
prepaid prepay
refund refunds
reservation reservations booking bookings
change changing modify reschedule
coverage cover covers covered
waiver cdw collision
exclude excludes exclusions
roadside breakdown breakdowns stranded assistance
lockout locked
insurance insured
newhire onboarding hires hire
privacy breach incident
vacation leave pto
checkout checkouts
return returns returning
driver drivers
surcharge surcharges
afterhours drop
fuel refuel refueling
late overdue
suv suvs crossover
economy compact
premium luxury
standard sedan"""
SYN = {w: line.split()[0] for line in GROUPS.splitlines() for w in line.split()}


def rewrite(q):
    q = (
        q.lower()
        .replace("’", "'")
        .replace("after hours", "afterhours")
        .replace("after-hours", "afterhours")
    )
    return re.sub(r"\b(broke down|breaks? down|stops running)\b", "breakdown", q)


@lru_cache(maxsize=4096)
def terms(text, domain=True):
    words = [
        w
        for w in re.findall(r"[a-z0-9]+", rewrite(text))
        if w not in STOP and len(w) > 1
    ]
    return tuple(SYN.get(w, w) if domain else w for w in words)


def embedding(text, model):
    # Sparse concept features and character trigrams preserve partial matches.
    vector = defaultdict(float)
    for w in terms(text, model == "domain"):
        vector[w] += 1
        for i in range(len(w) - 2):
            vector["_" + w[i : i + 3]] += 0.17
    norm = math.sqrt(sum(v * v for v in vector.values())) or 1
    return {k: v / norm for k, v in vector.items()}


def fuse(*rankings):
    scores = defaultdict(float)
    for ranking in rankings:
        for i, p in enumerate(ranking[:20], 1):
            scores[p] += 1 / (60 + i)
    return sorted(scores, key=scores.__getitem__, reverse=True)[:20]


def bm25(q, docs):
    counts = {p: Counter(terms(p.text, False)) for p in docs}
    avg = sum(c.total() for c in counts.values()) / len(docs) or 1
    scores = defaultdict(float)
    for t in set(terms(q, False)):
        df = sum(t in c for c in counts.values())
        idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
        for p, c in counts.items():
            if c[t]:
                scores[p] += (
                    idf * c[t] * 2.5 / (c[t] + 1.5 * (0.25 + 0.75 * c.total() / avg))
                )
    return sorted(scores, key=scores.__getitem__, reverse=True)[:20]


def sentences(p):
    return re.split(r"(?<=[.!?])\s+", p.body)


def relevance(q, p):
    requested = set(terms(q))
    title = set(terms(p.section))
    return (
        max(len(requested & set(terms(s))) for s in sentences(p))
        + 0.65 * len(requested & title)
        + 0.25 * len(requested & set(terms(p.body)))
    )


class Index:
    def __init__(self, docs, model="domain", cloud=None, *, faq_docs=None):
        self.docs = docs
        # Short search chunks can split a verified multi-sentence FAQ quote.
        self.faq_docs = docs if faq_docs is None else faq_docs
        self.cloud = cloud
        self.model = model
        self.vectors = {p: embedding(p.text, model) for p in docs}

    def search(self, q, role, location, mode, kind=None):
        pool = [p for p in self.docs if visible(p, role, location, kind)]
        if not pool:
            return []
        if self.cloud:
            vector = self.cloud.query(q, pool, role, location, kind)
        else:
            vec = embedding(q, self.model)
            vector = sorted(
                pool,
                key=lambda p: sum(
                    v * self.vectors[p].get(t, 0) for t, v in vec.items()
                ),
                reverse=True,
            )[:20]
        if mode == "semantic":
            return vector[:4]
        ranked = fuse(vector, bm25(q, pool))
        if mode == "rerank" and ranked:
            ranked = (
                self.cloud.rerank(q, ranked)
                if self.cloud
                else sorted(ranked, key=lambda p: relevance(q, p), reverse=True)
            )
        return ranked[:4]
