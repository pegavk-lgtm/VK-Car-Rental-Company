"""Explicit one-time operator command. Reuse a compatible index if it exists."""

import os
from time import sleep

import requests
from dotenv import load_dotenv, set_key

from vk import ROOT


def provision():
    load_dotenv(ROOT / ".env")
    headers = {"Api-Key": os.environ["PINECONE_API_KEY"]}
    url = "https://api.pinecone.io/indexes"
    name = "vk-rental"
    response = requests.get(f"{url}/{name}", headers=headers, timeout=20)
    if response.status_code == 404:
        response = requests.post(
            url,
            headers=headers,
            json={
                "name": name,
                "dimension": 1024,
                "metric": "cosine",
                "spec": {"serverless": {"cloud": "aws", "region": "us-east-1"}},
            },
            timeout=30,
        )
        response.raise_for_status()
    for _ in range(40):
        info = requests.get(f"{url}/{name}", headers=headers, timeout=15)
        info.raise_for_status()
        idx = info.json()
        if idx["metric"] != "cosine" or idx["dimension"] != 1024:
            raise ValueError("Incompatible index")
        if idx["status"]["ready"]:
            set_key(str(ROOT / ".env"), "PINECONE_HOST", idx["host"])
            print("vk-rental ready. Host saved.")
            return
        sleep(3)
    raise TimeoutError("Index still provisioning. Check the console.")


if __name__ == "__main__":
    provision()
