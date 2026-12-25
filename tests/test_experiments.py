import json

import pytest
from streamlit.testing.v1 import AppTest

from vk import ROOT
from vk.corpus import ingest
from vk.experiments import METRICS, answer, interpretation, retrieval_counts, strategy
from vk.faq import load_faqs

DATASET = json.loads((ROOT / "evaluation/results.json").read_text())
QUESTION = "What are the SUV daily rate and security deposit?"


@pytest.fixture(autouse=True)
def local(monkeypatch):
    monkeypatch.setenv("VK_MODE", "local")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")


def evaluation():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    app.segmented_control(key="nav").set_value("Evaluation").run()
    assert not app.exception
    return app


def test_overview_reporting_period():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    assert not app.exception
    assert [day.isoformat() for day in app.date_input[0].value] == [
        "2026-01-01",
        "2026-12-23",
    ]


def test_apply_restore_and_session_isolation():
    a = evaluation()
    a.selectbox(key="evaluation_local").select("Prompt v1").run()
    assert a.session_state["manual_config"] is None
    a.button(key="apply_vk").click().run()
    assert not a.exception and a.session_state["manual_config"] == "Prompt v1"
    assert a.segmented_control(key="ask_mode").value == "Manual"
    b = evaluation()
    assert b.session_state["manual_config"] is None
    a.segmented_control(key="nav").set_value("Ask VK").run()
    a.chat_input[0].set_value(QUESTION).run()
    old = a.session_state["history"][-1][1]
    assert old.configuration == "Prompt v1" and len(old.evidence) == 1
    assert old.ms > 0 and old.route == "Local search"
    a.segmented_control(key="nav").set_value("Evaluation").run()
    assert a.selectbox(key="evaluation_local").value == "Prompt v1"
    a.button(key="restore_vk").click().run()
    assert not a.exception
    assert a.segmented_control(key="ask_mode").value == "Automatic"
    assert a.selectbox(key="evaluation_local").value == DATASET["best"]
    a.segmented_control(key="nav").set_value("Ask VK").run()
    a.chat_input[0].set_value(QUESTION).run()
    latest = a.session_state["history"][-1][1]
    assert latest.configuration == DATASET["best"] and len(latest.evidence) == 2
    assert a.session_state["history"][0][1].configuration == "Prompt v1"


def test_mode_switch():
    a = evaluation()
    a.segmented_control(key="ask_mode").set_value("Manual").run()
    assert a.session_state["manual_config"] == DATASET["best"]
    a.selectbox(key="evaluation_local").select("Hybrid").run()
    a.button(key="apply_vk").click().run()
    assert a.session_state["manual_config"] == "Hybrid"
    a.segmented_control(key="ask_mode").set_value("Automatic").run()
    assert not a.exception and a.session_state["manual_config"] is None


def test_comparison_and_breakdown():
    a = evaluation()
    next(b for b in a.button if b.label == "Compare answers").click().run()
    assert not a.exception
    _, _, role, hosted, q, _, replies = a.session_state["comparison_result"]
    assert role == "customer" and not hosted and q == QUESTION
    assert [len(r.evidence) for r in replies] == [2, 1]
    assert not a.session_state["history"] and not a.session_state["manual_config"]
    picker = next(
        s for s in a.selectbox if s.label == "Question for retrieval breakdown"
    )
    assert len(picker.options) == 18
    assert all("new hires" not in s and "data breach" not in s for s in picker.options)
    breakdown = next(t.value for t in a.dataframe if "Rank" in t.value.columns)
    assert breakdown["Expected page"].tolist() == ["Yes", "Yes", "No", "No"]
    a.selectbox(key="metric_guide").select("mrr").run()
    assert any("first result" in m.value for m in a.markdown)


def test_scores_and_configurations():
    docs = tuple(ingest())
    for name, run in DATASET["runs"].items():
        assert retrieval_counts(run["rows"])[:3] == (60, 19, 19)
        assert all(interpretation(run, k) for k in METRICS)
        config = strategy(DATASET, name, False)
        result = answer(config, QUESTION, "customer", "All", "test", docs)
        expected = next(r for r in run["rows"] if r["question"] == QUESTION)
        assert result.message == expected["answer"]
        assert [f"{p.id}:{p.page}" for p in result.retrieved] == expected["retrieved"]
        assert all(p.role == "customer" for p in result.retrieved)
        assert config.prompt in result.settings and str(config.size) in result.settings
        hosted = strategy(DATASET, name, True)
        assert hosted.model == (
            "voyage-4-lite" if name == "Alternate embedding" else "voyage-4"
        )
    short = strategy(DATASET, "Short chunks", False)
    for item in load_faqs(docs):
        reply = answer(short, item.question, "customer", "All", "test", docs)
        assert reply.route == "Public FAQ" and tuple(reply.evidence) == item.evidence
