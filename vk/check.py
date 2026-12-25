"""Non-billable configuration checks. Never print credentials or API bodies."""

import os
import re

from dotenv import load_dotenv

from vk import ROOT


def hostname():
    value = os.getenv("PINECONE_HOST", "").strip().removeprefix("https://").rstrip("/")
    if not re.fullmatch(r"[a-zA-Z0-9.-]+\.pinecone\.io", value):
        raise ValueError(
            "PINECONE_HOST must be an index data host ending in .pinecone.io"
        )
    return "https://" + value


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    for k in [
        "VOYAGE_API_KEY",
        "PINECONE_API_KEY",
        "OPENROUTER_API_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
        "VK_STAFF_PASSWORD",
    ]:
        print(k, "set" if os.getenv(k) else "missing")
    hostname()
    print("Pinecone host format OK")
