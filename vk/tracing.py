"""One trace per request. Nested calls only receive explicit safe attributes."""

import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any


@dataclass
class Monitor:
    client: Any
    session: str
    content: bool = False
    configuration: str = ""
    feature: str = "rental-assistant"

    @classmethod
    def configured(cls, session, configuration="", feature="rental-assistant"):
        if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
            from langfuse import get_client

            return cls(
                get_client(),
                session,
                os.getenv("VK_TRACE_CONTENT", "false").lower() == "true",
                configuration,
                feature,
            )


current: ContextVar[Monitor | None] = ContextVar("monitor", default=None)


@contextmanager
def step(name, kind, **kwargs):
    monitor = current.get()
    if not monitor:
        yield None
        return
    with monitor.client.start_as_current_observation(
        name=name, as_type=kind, **kwargs
    ) as span:
        try:
            yield span
        except Exception as exc:
            span.update(level="ERROR", status_message=type(exc).__name__)
            raise RuntimeError("VK processing step failed") from None


def traced(monitor, index, q, role, mode, prompt, run):
    if not monitor:
        return run()
    from langfuse import propagate_attributes

    token = current.set(monitor)
    meta = {
        "role": role,
        "retrieval": mode,
        "prompt": prompt,
        "embedding": index.model,
        "feature": monitor.feature,
        "configuration": monitor.configuration or mode,
    }
    allow = monitor.content and role == "customer"
    try:
        with step(
            "vk-policy-answer",
            "chain",
            input=q if allow else {"characters": len(q), "role": role},
        ) as root:
            with propagate_attributes(
                session_id=monitor.session,
                metadata=meta,
                tags=["vk", "hosted" if index.cloud else "local"],
                trace_name="vk-policy-answer",
            ):
                result = run()
                result.trace_id = root.trace_id
                root.update(
                    output=result.message
                    if allow
                    else {"decision": result.status, "citations": len(result.evidence)},
                    metadata={**meta, "decision": result.status, "usage": result.usage},
                )
                return result
    finally:
        current.reset(token)
