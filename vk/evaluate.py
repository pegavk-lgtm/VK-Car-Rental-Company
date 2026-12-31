"""Measure all configurations against the same reference pages and phrases."""

import argparse
import json
from statistics import mean
from uuid import uuid4

from dotenv import load_dotenv

from vk import ROOT
from vk.assistant import ask
from vk.corpus import ingest
from vk.search import Index
from vk.tracing import Monitor

DIR = ROOT / "evaluation"
CONFIGS = {
    "Semantic": ("semantic", 480, 64, "domain", "v2"),
    "Hybrid": ("hybrid", 480, 64, "domain", "v2"),
    "Reranked": ("rerank", 480, 64, "domain", "v2"),
    "Short chunks": ("rerank", 40, 8, "domain", "v2"),
    "Alternate embedding": ("rerank", 480, 64, "character", "v2"),
    "Prompt v1": ("rerank", 480, 64, "domain", "v1"),
}


def ref(p):
    return f"{p.id}:{p.page}"


def grade(case, reply):
    target = set(case["sources"])
    found = [ref(p) for p in reply.retrieved]
    cited = [ref(p) for p, s in reply.evidence]
    hits = set(found) & target
    answer = reply.status == "answer"
    valid = [s in p.body and p in reply.retrieved for p, s in reply.evidence]
    expected = all(t.lower() in reply.message.lower() for t in case["expected"])
    ok = reply.status == case["status"] and expected and target == set(cited)
    if ok:
        why = (
            "All reference facts and pages matched."
            if target
            else "Expected safeguard triggered."
        )
    elif target - set(found):
        why = "Missing reference in top four. Review synonyms, chunk boundaries or ranking."
    elif not target:
        why = "Unexpected response type. Review intent and access checks."
    elif not answer:
        why = "Evidence gate rejected a retrieved answer. Review unmapped terms and thresholds."
    elif target - set(cited):
        why = "Selector omitted a required page. Split the request into clauses."
    else:
        why = "Unexpected quote or missing fact. Review conditions, class and time qualifiers."
    return dict(
        **case,
        result=reply.status,
        answer=reply.message,
        retrieved=found,
        citations=cited,
        hit=int(bool(hits)) if target else None,
        precision=len(hits) / 4 if target else None,
        recall=len(hits) / len(target) if target else None,
        mrr=next((1 / i for i, x in enumerate(found, 1) if x in target), 0)
        if target
        else None,
        correctness=int(ok),
        faithfulness=mean(valid) if answer and valid else None,
        citation=mean([x in target for x in cited]) if answer and cited else None,
        refusal=int(reply.status == "refuse") if case["status"] == "refuse" else None,
        ms=reply.ms,
        usage=reply.usage,
        diagnosis=why,
    )


def summarize(rows):
    result = {}
    for key in (
        "hit",
        "precision",
        "recall",
        "mrr",
        "correctness",
        "faithfulness",
        "citation",
        "refusal",
        "ms",
    ):
        vals = [r[key] for r in rows if r[key] is not None]
        result[key] = mean(vals) if vals else None
    return result


def report(runs, folder, hosted):
    def fmt(v):
        return "n/a" if v is None else f"{v:.2%}"

    lines = [
        "# VK retrieval evaluation",
        "",
        (
            "Hosted provider run"
            if hosted
            else "Local CPU run. No external API calls or API charges."
        )
        + " Each configuration used the same 20 development questions, including 15 stress cases. These cases informed development. Test on unseen questions before generalizing.",
        "",
        "| Configuration | Hit@4 | P@4 | Recall@4 | MRR | Correct | Faithful | Citations | Refusal | Mean ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, run in runs.items():
        metrics = run["metrics"]
        lines.append(
            "| "
            + name
            + " | "
            + " | ".join(fmt(v) for k, v in metrics.items() if k != "ms")
            + f" | {metrics['ms']:.3f} |"
        )
    lines += [
        "",
        "Hit, precision, recall and reciprocal rank use 15 answerable cases and distinct document pages. Precision divides matched pages by four slots. Most questions have one relevant page, so a full list with that single page scores 25%. Hit rate alone cannot establish 90% retrieval relevance.",
        "",
        "Correctness requires the expected action, reference phrases and exact set of pages. Faithfulness measures literal source support of emitted quotes. Citation accuracy measures the fraction of cited pages in the reference set per answered question. Neither proves the quote addresses the question. Refusal uses the three explicit refusal cases. Clarifications count toward correctness. Timings include query processing and exclude index setup. One pass per configuration may include warm caches.",
        "",
        "Every configuration checks the same public FAQs before policy search. The end-to-end scores include FAQ matches. Policy-backed FAQs use the full policy passages so short search chunks do not split verified quotes.",
        "",
        "Each run stores the chunk size and overlap in approximate tokens. Local embedding variants use sparse domain concepts or character features. Both prompts select evidence for multiple topics. Prompt v2 also checks when to ask for a vehicle class. Hosted v1 and v2 use different instructions. Short chunks deliberately force splits in these small policies.",
        "",
        "## Selection",
        "",
    ]
    best = max(
        runs,
        key=lambda n: (
            tuple(
                runs[n]["metrics"][k] or 0
                for k in ("correctness", "recall", "mrr", "precision")
            )
            + (-runs[n]["metrics"]["ms"],)
        ),
    )
    lines.append(
        f"{best} ranked first on correctness, then recall, MRR, precision and latency. "
        + (
            "Compare itemized token charges before promotion. Unpriced usage is unknown, never assumed free. Pinecone and tracing charges are excluded."
            if hosted
            else "All local variants have identical zero API cost."
        )
    )
    for name, run in runs.items():
        failures = [str(r["id"]) for r in run["rows"] if not r["correctness"]]
        lines.append(
            f"\n**{name}** failed cases "
            + (", ".join(failures) if failures else "none")
            + "."
        )
    lines += ["", "## Question review", ""]
    for i, row in enumerate(runs[best]["rows"]):
        lines.extend(
            [
                f"### {i + 1}. {row['question']}",
                "",
                f"Expected {row['status']} · {', '.join(row['expected'])} · {', '.join(row['sources'])}",
                "",
                row["answer"],
                "",
                f"Retrieved {', '.join(row['retrieved']) or 'none'}. {row['diagnosis']}",
                "",
            ]
        )
        for name, run in runs.items():
            r = run["rows"][i]
            if not r["correctness"]:
                lines.append(f"- {name} — {r['diagnosis']}")
        lines.append("")
    (folder / "report.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf8")
    (folder / "results.json").write_text(
        json.dumps(dict(best=best, runs=runs), indent=2), encoding="utf8"
    )
    print("\n".join(lines[:12]), "\nSelected", best)


def evaluate(hosted=False):
    load_dotenv(ROOT / ".env")
    cases = json.loads((DIR / "golden.json").read_text())
    folder = DIR / "hosted" if hosted else DIR
    folder.mkdir(exist_ok=True)
    runs = {}
    faq_docs = ingest(DIR.parent / "data/policies")
    for name, (mode, size, overlap, model, prompt) in CONFIGS.items():
        docs = ingest(DIR.parent / "data/policies", size, overlap)
        cloud = None
        setup = {}
        if hosted:
            from vk.cloud import Cloud

            model = "voyage-4" if model == "domain" else "voyage-4-lite"
            cloud = Cloud(docs, model)
            setup = cloud.sync(docs)
        idx = Index(docs, model, cloud, faq_docs=faq_docs)
        monitor = (
            Monitor.configured(str(uuid4()), name, "benchmark") if hosted else None
        )
        rows = [
            grade(
                c,
                ask(
                    idx,
                    c["question"],
                    c["role"],
                    mode=mode,
                    prompt=prompt,
                    monitor=monitor,
                ),
            )
            for c in cases
        ]
        runs[name] = dict(
            config=[mode, size, overlap, model, prompt],
            metrics=summarize(rows),
            rows=rows,
            index_usage=setup,
        )
        if monitor:
            monitor.client.flush()
    report(runs, folder, hosted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hosted", action="store_true")
    evaluate(parser.parse_args().hosted)
