"""Run one synthetic question and read back its trace to check instrumentation."""

import argparse
import time
from uuid import uuid4

from dotenv import load_dotenv

from vk import ROOT
from vk.assistant import ask
from vk.corpus import ingest
from vk.search import Index
from vk.tracing import Monitor


def smoke(hosted=False):
    load_dotenv(ROOT / ".env")
    session = str(uuid4())
    monitor = Monitor.configured(session)
    if not monitor:
        raise RuntimeError("Set Langfuse credentials first")
    docs = ingest(ROOT / "data/policies")
    cloud = None
    if hosted:
        from vk.cloud import Cloud

        cloud = Cloud(docs)
        print("Index usage", cloud.sync(docs))
    question = "What are the SUV daily rate and security deposit?"
    result = ask(Index(docs, cloud=cloud), question, monitor=monitor)
    monitor.client.flush()
    print(result.status, result.usage, result.message)
    print(monitor.client.get_trace_url(trace_id=result.trace_id), flush=True)
    for _ in range(12):
        time.sleep(3)
        try:
            items = monitor.client.api.observations.get_many(
                trace_id=result.trace_id, fields="core,basic,io,usage,metadata"
            ).data
        except Exception as exc:
            print("Readback retry", type(exc).__name__)
            continue
        print(
            "Observed",
            [(x.name, x.type, bool(x.parent_observation_id), x.level) for x in items],
        )
        required = {"vk-policy-answer", "search-policies", "verify-evidence"}
        if hosted:
            required.update(["quote-selection", "embed-query", "rerank-policies"])
        if required.issubset({x.name for x in items}):
            assert all(o.session_id == session for o in items)
            assert all(
                x.parent_observation_id for x in items if x.name != "vk-policy-answer"
            )
            if not monitor.content:
                assert question not in str(items)
            assert "$85" in result.message and "$350" in result.message
            print("Trace hierarchy, session and citations verified")
            return
    raise RuntimeError("Trace hierarchy not verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hosted", action="store_true")
    smoke(parser.parse_args().hosted)
