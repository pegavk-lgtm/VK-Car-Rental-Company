"""A manifest is the trust boundary. Only operators can add files."""

import json
import re
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from vk import DATA, ROOT


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    file: str
    role: str
    kind: str
    location: str
    version: int
    page: int
    section: str
    body: str

    @property
    def key(self):
        return sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()

    @property
    def text(self):
        return f"{self.title} | {self.section}\n{self.body}"


def pages(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        return [p.extract_text() or "" for p in PdfReader(path).pages]
    if suffix == ".docx":
        from docx import Document
        from docx.text.paragraph import Paragraph

        lines = []
        for item in Document(path).iter_inner_content():
            if isinstance(item, Paragraph):
                prefix = "# " if item.style.name.startswith("Heading") else ""
                lines.append(prefix + item.text)
            else:
                lines.extend(" | ".join(c.text for c in row.cells) for row in item.rows)
        raw = "\n".join(lines)
    elif suffix in {".md", ".txt"}:
        raw = path.read_text(encoding="utf-8-sig")
    else:
        raise ValueError("Unsupported document format")
    return re.split(r"(?m)^---[ \t]*$|\f", raw)


def windows(text, size, overlap):
    # Approximate tokens. End at sentence boundaries when possible.
    words = list(re.finditer(r"\w+|[^\s\w]", text))
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        if end < len(words):
            for k in range(end, start + max(overlap, size // 2), -1):
                if (
                    words[k - 1].group() in ".!?"
                    and words[k].start() > words[k - 1].end()
                ):
                    end = k
                    break
        yield text[words[start].start() : words[end - 1].end()]
        if end == len(words):
            break
        start = end - overlap
        for k in range(start, end):
            if words[k - 1].group() in ".!?" and words[k].start() > words[k - 1].end():
                start = k
                break


def ingest(directory=None, size=480, overlap=64):
    if not 0 <= overlap < size:
        raise ValueError("Invalid overlap")
    roots = [Path(directory)] if directory else [DATA / "policies", ROOT / "private"]
    latest = {}
    for root in roots:
        manifest = root / "manifest.json"
        if not directory and root == ROOT / "private" and not manifest.exists():
            continue
        for entry in json.loads(manifest.read_text(encoding="utf8")):
            path = (root / entry["file"]).resolve()
            if (
                not path.is_relative_to(root.resolve())
                or entry["role"] not in {"staff", "customer"}
                or type(entry["version"]) is not int
            ):
                raise ValueError("Invalid document access or version")
            key = (entry["id"], entry["location"])
            old = latest.get(key)
            if old and old[0]["version"] == entry["version"] and old != (entry, path):
                raise ValueError("Two documents share a policy version")
            if not old or entry["version"] > old[0]["version"]:
                latest[key] = (entry, path)
    chunks = {}
    for entry, path in latest.values():
        section = entry["title"]
        content = pages(path)
        if not any(p.strip() for p in content):
            raise ValueError(f"No text found in {path.name}")
        for num, page in enumerate(content, 1):
            for part in re.split(r"(?m)(^#{1,6}[ \t]+[^\n]+$)", page):
                if part.startswith("#"):
                    section = part.strip("# ").strip()
                    continue
                clean = " ".join(part.replace("\x00", " ").split())
                for body in windows(clean, size, overlap):
                    p = Passage(**entry, section=section, page=num, body=body)
                    chunks[p.key] = p
    return list(chunks.values())


def visible(p, role, location, kind=None):
    return (
        (p.role == "customer" or role == "staff")
        and p.location in {"All", location}
        and (not kind or p.kind == kind)
    )
