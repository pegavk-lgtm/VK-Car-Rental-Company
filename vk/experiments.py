"""Configuration-aware answers and summaries for the VK evaluation screen."""

from dataclasses import dataclass
from functools import lru_cache

from vk.assistant import ask
from vk.corpus import ingest
from vk.faq import load_faqs, match_faq
from vk.search import Index
from vk.tracing import Monitor


@dataclass(frozen=True)
class Strategy:
    name: str
    method: str
    size: int
    overlap: int
    model: str
    prompt: str
    hosted: bool


def strategy(dataset, name, hosted):
    method, size, overlap, model, prompt = dataset["runs"][name]["config"]
    if hosted and model in {"domain", "character"}:
        model = "voyage-4-lite" if model == "character" else "voyage-4"
    return Strategy(name, method, size, overlap, model, prompt, hosted)


@lru_cache(maxsize=12)
def build_index(hosted, model, chunks, faq_docs):
    # Only indexes are shared. Questions, selections and answers stay in the session.
    cloud = None
    if hosted:
        from vk.cloud import Cloud

        cloud = Cloud(chunks, model)
    return Index(chunks, model, cloud, faq_docs=faq_docs)


def answer(config, question, role, branch, session, docs, *, comparison=False):
    faq = match_faq(question, load_faqs(docs), branch)
    chunks = docs
    if not faq and (config.size, config.overlap) != (480, 64):
        chunks = tuple(ingest(size=config.size, overlap=config.overlap))
    index = build_index(config.hosted and not faq, config.model, chunks, docs)
    monitor = Monitor.configured(
        session, config.name, "answer-comparison" if comparison else "rental-assistant"
    )
    reply = ask(
        index,
        question,
        role,
        branch,
        mode=config.method,
        prompt=config.prompt,
        monitor=monitor,
    )
    reply.configuration = config.name
    if reply.route == "Public FAQ":
        reply.settings = "Matched a verified public FAQ before policy search. This lookup is shared by all configurations."
    else:
        reply.settings = (
            f"Search method · {config.method}  |  Embedding · {config.model}  |  "
            f"Chunk size · {config.size} tokens  |  Overlap · {config.overlap} tokens  |  Prompt · {config.prompt}"
        )
    return reply


def retrieval_counts(rows):
    scored = [r for r in rows if r["sources"]]
    slots = 4 * len(scored)
    possible = sum(min(4, len(set(r["sources"]))) for r in scored)
    hits = sum(len(set(r["retrieved"][:4]) & set(r["sources"])) for r in scored)
    first = sum(r["mrr"] == 1 for r in scored)
    return slots, possible, hits, first


# Table labels and explanations are also used by the interactive guide and plot.
METRICS = {
    "correctness": (
        "Correctness",
        "Answer accuracy",
        "Share of cases with the expected response type, required facts and citations. A correct clarification or refusal also counts.",
    ),
    "mrr": (
        "MRR",
        "Mean Reciprocal Rank",
        "Scores the first relevant page. First place earns 100%, second 50%, third 33.3%, fourth 25% and a miss 0%. MRR averages those scores.",
    ),
    "precision": (
        "Precision @4",
        "Relevant search results",
        "Counts distinct expected pages found in the first four slots, divided by four per question. Unused slots still count.",
    ),
    "recall": (
        "Recall @4",
        "Required information found",
        "Share of expected pages found among the first four results, averaged across questions that require evidence.",
    ),
    "hit": (
        "Hit @4",
        "At least one match",
        "Share of evidence questions with at least one expected page among the first four results.",
    ),
    "faithfulness": (
        "Faithfulness",
        "Source support",
        "How often quoted text appears in a retrieved passage. A supported quote may still miss the point of a question.",
    ),
    "citation": (
        "Citations",
        "Citation accuracy",
        "Average share of cited pages that belong to the expected sources for each answered question.",
    ),
    "refusal": (
        "Refusal",
        "Correct refusals",
        "Share of cases that required a refusal where the assistant correctly declined to answer.",
    ),
    "ms": (
        "Latency (ms)",
        "Response time in milliseconds",
        "Average time to process a question, excluding index setup and display. One second is 1,000 milliseconds.",
    ),
}


def display_metric(key, value):
    if value is None:
        return "N/A"
    return f"{value:,.2f} ms" if key == "ms" else f"{value:.2%}"


def interpretation(run, key):
    rows = run["rows"]
    slots, possible, hits, first = retrieval_counts(rows)
    n = slots // 4
    if run["metrics"][key] is None:
        return "No questions qualified for this metric."
    if key == "correctness":
        correct = sum(r["correctness"] for r in rows)
        missing = sum(
            not r["correctness"] and bool(set(r["sources"]) - set(r["retrieved"]))
            for r in rows
        )
        return f"{correct} of {len(rows)} cases passed. " + (
            f"{missing} failures missed a reference page. {len(rows) - correct - missing} failed despite having all required pages or requiring none."
            if correct < len(rows)
            else "All required facts, sources and response types matched the test cases."
        )
    if key == "mrr":
        return f"The first result was relevant for {first} of {n} questions. Later matches and misses reduce the score."
    if key == "precision":
        return f"{hits} of {slots} slots matched distinct expected pages. The reference answers allow at most {possible} matches."
    if key == "recall":
        complete = sum(r["recall"] == 1 for r in rows)
        return f"All required pages were found for {complete} of {n} evidence questions. Partial matches receive partial credit."
    if key == "ms":
        return f"Times ranged from {min(r['ms'] for r in rows):.2f} to {max(r['ms'] for r in rows):.2f} ms. Repeated lookups can benefit from caching."
    eligible = [r for r in rows if r[key] is not None]
    full = sum(r[key] == 1 for r in eligible)
    return (
        f"{full} of {len(eligible)} eligible cases earned full credit. The remaining cases received partial or zero credit."
        if full < len(eligible)
        else f"All {full} eligible cases received full credit."
    )
