"""Public FAQ answers, evidence, permissions and the Ask VK interface."""

import json
from dataclasses import replace

import pytest

from vk import ROOT
from vk.assistant import ask
from vk.corpus import ingest, visible
from vk.faq import FILE, browse, load_faqs, match_faq
from vk.search import Index


@pytest.fixture(scope="module")
def index():
    return Index(ingest(), "character")


def test_every_public_faq_and_alias(index):
    rows = json.loads(FILE.read_text(encoding="utf8"))
    items = load_faqs(index.docs)
    assert len(items) == len(rows) >= 60
    assert len({item.question for item in items}) == len(rows)
    for item, row in zip(items, rows, strict=True):
        for form in [item.question, *row["aliases"]]:
            result = ask(index, form)
            assert result.status == "answer", form
            assert tuple(result.evidence) == item.evidence, form
            assert all(
                visible(p, "customer", item.location)
                and quote in p.body
                and quote in result.message
                for p, quote in result.evidence
            )
            assert "[1]" in result.message


@pytest.mark.parametrize(
    ("question", "phrase"),
    [
        ("Can I rent if I'm 22?", "$25"),
        ("How much does it cost to rent an SUV?", "$85"),
        ("Are dogs allowed in the car?", "carrier"),
        ("May I get my receipt?", "itemized receipt"),
        ("What is your cancellation policy?", "24 hours"),
        ("Can I add my wife as a driver?", "attend pickup"),
        ("How can I extend the rental?", "extension"),
        ("What if I am in an accident?", "incident"),
        ("How do I get a reciept?", "itemized receipt"),
    ],
)
def test_typed_questions(index, question, phrase):
    reply = ask(index, question)
    assert reply.status == "answer" and phrase in reply.message, reply.message


def test_visibility_and_evidence(index):
    items = load_faqs(index.docs)
    ohare = next(item for item in items if item.location == "O'Hare")
    assert not browse(items, "Midway", "All topics", "after hours")
    assert ask(index, "Can I return after hours?").status == "clarify"
    assert (
        "garage B" in ask(index, "Can I return after hours?", location="O'Hare").message
    )
    assert "garage B" not in ask(index, ohare.question, location="Midway").message
    assert ask(index, "Can I bring a dog?", kind="manual").status == "refuse"
    assert ask(index, "How much is the pet cleaning fee?").status != "answer"
    for change in ({"body": "Superseded."}, {"role": "staff"}):
        revised = load_faqs(
            [replace(p, **change) if p.id == "deposit" else p for p in index.docs]
        )
        assert match_faq("How much is the deposit?", revised, "All") is None


def test_browse_and_chat(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("VK_MODE", "local")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.segmented_control[0].set_value("Ask VK").run()
    app.selectbox(key="faq_topic").select("Vehicles and extras").run()
    app.text_input(key="faq_search").set_value("dog").run()
    app.button(key="faq_Can I bring a pet?").click().run()
    assert not app.exception and len(app.chat_message) == 2
    assert "carrier" in app.session_state["history"][-1][1].message
    app.chat_input[0].set_value("Where can I get a receipt?").run()
    assert "itemized receipt" in app.session_state["history"][-1][1].message
    app.chat_input[0].set_value("Can my dog drive to Mars?").run()
    assert app.session_state["history"][-1][1].status == "refuse"
    assert any((b.key or "").startswith("suggest_") for b in app.button)
    next(b for b in app.button if b.label == "New chat").click().run()
    assert not app.exception and not app.session_state["history"]
    assert not app.text_input(key="faq_search").value
    assert app.selectbox(key="faq_topic").value == "All topics"
    monkeypatch.setenv("VK_MODE", "hosted")
    monkeypatch.setenv("VOYAGE_API_KEY", "")
    app.chat_input[0].set_value("Can I bring my dog?").run()
    assert not app.error and "carrier" in app.session_state["history"][-1][1].message


def test_ask_vk_topic_navigation_and_followups(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("VK_MODE", "local")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.segmented_control[0].set_value("Ask VK").run()
    assert not app.exception
    assert len([b for b in app.button if (b.key or "").startswith("featured_")]) == 6
    app.button(key="more_Returns and billing").click().run()
    assert app.selectbox(key="faq_topic").value == "Returns and billing"
    app.text_input(key="faq_search").set_value("xxzzt").run()
    assert any("No matching FAQs" in msg.value for msg in app.info)
    next(b for b in app.button if b.label == "Clear filters").click().run()
    app.button(key="featured_What if the car has a flat tire?").click().run()
    assert not app.exception and len(app.chat_message) == 2
    assert "roadside assistance" in app.session_state["history"][-1][1].message
    next(b for b in app.button if (b.key or "").startswith("suggest_")).click().run()
    assert not app.exception and len(app.chat_message) == 4
    app.selectbox(key="ask_branch").select("Midway").run()
    assert not app.exception and not app.session_state["history"]
    app.button(key="more_Returns and billing").click().run()
    assert not any("O’Hare" in b.label for b in app.button)
    assert app.selectbox(key="ask_branch").value == "Midway"


def test_question_drafts_and_new_chat(monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("VK_MODE", "local")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.segmented_control[0].set_value("Ask VK").run()
    app.selectbox(key="ask_branch").select("Midway").run()
    app.text_input(key="faq_search").set_value("dog").run()
    app.button(key="draft_Rates").click().run()
    assert not app.exception and not app.session_state["history"]
    app.chat_input[0].set_value("  How much is the SUV deposit?  ").run()
    assert len(app.chat_message) == 2
    assert app.session_state["history"][0][0] == "How much is the SUV deposit?"
    session = app.session_state["session"]
    app.button(key="edit_last").click().run()
    assert len(app.chat_message) == 2
    app.button(key="new_chat").click().run()
    assert not app.exception and not app.chat_message
    assert app.session_state["session"] != session
    assert app.selectbox(key="ask_branch").value == "Midway"
    assert app.text_input(key="faq_search").value == ""
    app.chat_input[0].set_value("  ").run()
    assert not app.session_state["history"]
