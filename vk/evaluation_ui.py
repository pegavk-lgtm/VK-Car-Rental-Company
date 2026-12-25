"""Interactive configuration controls and saved retrieval diagnostics."""

from textwrap import wrap

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from vk import DATA
from vk.corpus import ingest
from vk.experiments import (
    METRICS,
    answer,
    display_metric,
    interpretation,
    retrieval_counts,
    strategy,
)
from vk.ledger import BRANCHES

CONFIGURATION_GUIDE = {
    "Semantic": (
        "Meaning-Based Search",
        "Looks for passages with a similar meaning, so a question about a deposit can find a policy about a security hold.",
    ),
    "Hybrid": (
        "Smart Search — Keywords + Meaning",
        "Matches exact words like SUV and also looks for related terms like deposit and hold.",
    ),
    "Reranked": (
        "Relevance-Optimized Search",
        "Starts with hybrid search, then checks the matches again to put the most relevant passages first.",
    ),
    "Short chunks": (
        "Fine-Grained Document Search",
        "Searches smaller sections of each policy to isolate details such as a fee or a mileage limit.",
    ),
    "Alternate embedding": (
        "Alternative Text Matching",
        "Compares words and short letter patterns, so similar spellings can match even when the words are missing from VK’s synonym list.",
    ),
    "Prompt v1": (
        "Basic Answer Generation",
        "Uses an earlier approach that picks one sentence and can miss part of a question about both rates and deposits.",
    ),
}


def configuration_picker(runs, best, hosted_run):
    def option(name):
        label = name
        if name in CONFIGURATION_GUIDE:
            label = f"{name} ({CONFIGURATION_GUIDE[name][0]})"
        return f"{label}  ★" if name == best else label

    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown("**Configuration**", width="content")
        st.badge(f"Recommended · {best}", icon=":material/star:", color="green")
    names = list(runs)
    selected = st.selectbox(
        "Configuration",
        names,
        index=names.index(best),
        format_func=option,
        label_visibility="collapsed",
        key="evaluation_hosted" if hosted_run else "evaluation_local",
        persist_state="session",
    )
    _, description = CONFIGURATION_GUIDE.get(
        selected, (selected, "View the saved results for this configuration.")
    )
    if hosted_run and selected == "Alternate embedding":
        description = "Uses Voyage 4 Lite to compare the meaning of questions and policy passages, with the same reranking step."
    elif hosted_run and selected == "Prompt v1":
        description = "Uses simpler instructions to select sentences, which can miss details in a question with several parts."
    st.markdown(
        description,
        help="SUV means sport utility vehicle. FAQ means frequently asked question. Prompt v1 uses the first version of the answer instructions.",
    )
    return selected


def friendly(name):
    return (
        f"{name} ({CONFIGURATION_GUIDE[name][0]})"
        if name in CONFIGURATION_GUIDE
        else name
    )


def active_indicator(active, manual, hosted):
    mode = "Manual" if manual else "Automatic"
    source = "Hosted" if hosted else "Local"
    st.markdown(
        f":green-badge[:material/check_circle: Active · {active}]  **{mode}** · {source}",
        help=f"{friendly(active)}. This setting applies to your browser session. Use Evaluation to change it.",
    )


def activate(name):
    st.session_state.manual_config = name
    st.session_state.ask_mode = "Manual" if name else "Automatic"


def set_mode(active):
    st.session_state.manual_config = (
        active if st.session_state.ask_mode == "Manual" else None
    )


def restore(best, hosted_run):
    activate(None)
    st.session_state["evaluation_hosted" if hosted_run else "evaluation_local"] = best


def controls(selected, active, recommended, hosted_run, hosted):
    manual = bool(st.session_state.get("manual_config"))
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.segmented_control(
            "Configuration mode",
            ["Automatic", "Manual"],
            required=True,
            default=None
            if "ask_mode" in st.session_state
            else ("Manual" if manual else "Automatic"),
            key="ask_mode",
            on_change=set_mode,
            args=(active,),
            label_visibility="collapsed",
            size="large",
            persist_state="session",
            help="Automatic follows the recommendation. Manual keeps the current configuration until you apply another one.",
        )
        st.button(
            "Apply to Ask VK",
            icon=":material/check:",
            type="primary",
            key="apply_vk",
            on_click=activate,
            args=(selected,),
            help="Use this configuration for future questions in this session and switch to Manual.",
        )
        st.button(
            "Restore Recommended",
            icon=":material/restart_alt:",
            key="restore_vk",
            on_click=restore,
            args=(recommended, hosted_run),
            help="Return to Automatic and select the recommended configuration.",
        )
        active_indicator(active, manual, hosted)
    if hosted_run != hosted:
        st.caption(
            f"Showing {'hosted' if hosted_run else 'local'} scores. Apply uses the corresponding {'hosted' if hosted else 'local'} configuration. Automatic follows {recommended}."
        )
    if hosted:
        st.caption(
            "Live questions can incur provider charges. Hosted search needs an indexed namespace for the selected model and chunk size."
        )


def details(reply):
    st.caption(
        f"{reply.configuration} · {reply.route} · {reply.ms:,.2f} ms",
        help="ms means milliseconds of answer processing, excluding index setup and display. FAQ means frequently asked question.",
    )
    with st.expander(
        f"Retrieval details ({len(reply.retrieved)})", icon=":material/manage_search:"
    ):
        st.caption(
            reply.settings,
            help="A chunk is a section of a policy. Overlap is the text shared by adjacent chunks. Tokens are approximate units of text. v1 and v2 are the first and second answer instructions.",
        )
        if not reply.retrieved:
            st.write("No policy passages were returned for this question.")
        for n, p in enumerate(reply.retrieved, 1):
            used = any(p == source for source, _ in reply.evidence)
            ref = "FAQ" if p.kind == "faq" else "page"
            st.markdown(
                f"**{n}. {p.title}** · {ref} {p.page} · {'Cited' if used else 'Retrieved'}"
            )
            st.caption(f"{p.file} · {p.section}")


def compare_answers(active, dataset, hosted, role):
    st.markdown(
        "**Compare two live answers**",
        help="Both configurations get the same question, location and access level. This does not change Ask VK or its chat history.",
    )
    names = list(dataset["runs"])
    left, right = st.columns(2)
    first = left.selectbox(
        "First configuration",
        names,
        index=names.index(active),
        format_func=friendly,
        key="compare_first",
    )
    others = [n for n in names if n != first]
    second = right.selectbox(
        "Second configuration",
        others,
        index=others.index("Prompt v1") if "Prompt v1" in others else 0,
        format_func=friendly,
        key=f"compare_second_{first}",
    )
    with st.form("live_comparison"):
        question = st.text_input(
            "Question",
            key="comparison_question",
            value="What are the SUV daily rate and security deposit?",
            max_chars=500,
            help="SUV means sport utility vehicle. Leave out personal information.",
        )
        with st.container(horizontal=True, vertical_alignment="center"):
            branch = st.selectbox(
                "Comparison location",
                ["All", *BRANCHES],
                key="compare_branch",
                width=190,
                label_visibility="collapsed",
                icon=":material/location_on:",
            )
            submit = st.form_submit_button(
                "Compare answers", type="primary", icon=":material/compare_arrows:"
            )
        st.caption(
            "Each comparison may make two paid hosted requests."
            if hosted
            else "Local comparison · No hosted model calls. Shared FAQ matches can give identical answers."
        )
    ss = st.session_state
    if submit:
        ss.pop("comparison_result", None)
        if not question.strip():
            st.warning("Enter a question to compare.")
            return
        with st.spinner("Checking both configurations…"):
            try:
                docs = tuple(ingest())
            except (OSError, ValueError, KeyError):
                st.error("Could not read the VK policies. Check the document manifest.")
                return
            replies = []
            for name in (first, second):
                try:
                    replies.append(
                        answer(
                            strategy(dataset, name, hosted),
                            question.strip(),
                            role,
                            branch,
                            ss.session,
                            docs,
                            comparison=True,
                        )
                    )
                except Exception:
                    replies.append(None)
            ss.comparison_result = (
                first,
                second,
                role,
                hosted,
                question.strip(),
                branch,
                replies,
            )
    prior = ss.get("comparison_result")
    if not prior or prior[:4] != (first, second, role, hosted):
        return
    _, _, _, _, asked, location, replies = prior
    st.caption(f"Last comparison · {location}")
    st.text(asked)
    for col, name, reply in zip(st.columns(2), (first, second), replies, strict=True):
        with col.card(name, icon=":material/chat:"):
            if reply is None:
                st.error(
                    "Could not run this configuration. Check its index and service settings."
                )
                continue
            st.badge(
                reply.status.title(),
                color="green" if reply.status == "answer" else "orange",
            )
            st.write(reply.message.replace("$", "\\$"))
            for i, (p, _) in enumerate(reply.evidence, 1):
                with st.expander(f"[{i}] {p.title} · {p.page}"):
                    st.text(p.body)
            details(reply)
    if all(r is not None and r.route == "Public FAQ" for r in replies):
        st.info(
            "Both configurations found the same verified FAQ before searching policy documents. Try a question combining a rate and a deposit to compare policy search."
        )


def metric_help(key):
    _, long_name, meaning = METRICS[key]
    return f"{long_name}. {meaning}"


def performance(run, runs, selection, colors):
    m = run["metrics"]
    rows = run["rows"]
    correct = sum(r["correctness"] for r in rows)
    grid = st.grid(columns=4, min_column_width=180)
    for name, value, help_text in [
        ("Correct", f"{correct} / {len(rows)}", metric_help("correctness")),
        (
            "Failed",
            len(rows) - correct,
            "Cases that missed the expected response type, facts or source pages.",
        ),
        ("Recall @4", display_metric("recall", m["recall"]), metric_help("recall")),
        ("Mean latency", display_metric("ms", m["ms"]), metric_help("ms")),
    ]:
        grid.metric(name, value, help=help_text, border=True)
    with st.container(border=True, key="comparison"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(
                "**Configuration comparison**",
                width="stretch",
                help="Hover over a bar for the definition. Select a legend entry to hide or show it.",
            )
            focus = st.toggle(
                "Selected only",
                key="focus_plot",
                help="Show larger bars for the selected configuration, useful on smaller screens.",
            )
        names = [selection] if focus else list(runs)
        fig = go.Figure()
        for key, color in zip(
            ("correctness", "mrr", "precision", "recall"), colors, strict=True
        ):
            label, full, definition = METRICS[key]
            values = [runs[n]["metrics"][key] for n in names]
            fig.add_bar(
                name=label,
                x=names,
                y=values,
                marker_color=color,
                marker_pattern_shape="/" if key == "mrr" else "",
                text=[
                    f"{v * 100:.1f}".removesuffix(".0") + "%" if v is not None else ""
                    for v in values
                ],
                textposition="outside",
                textfont=dict(size=12 if focus else 11, color="#163D32"),
                textangle=0 if focus else -90,
                constraintext="none",
                cliponaxis=False,
                hovertemplate="<b>%{x}</b><br>"
                + label
                + " · "
                + full
                + "<br>%{y:.2%}<br>"
                + "<br>".join(wrap(definition, 46))
                + "<extra></extra>",
            )
        fig.update_layout(
            height=385,
            bargap=0.16,
            margin=dict(l=45, r=12, t=16, b=30),
            font=dict(color="#304d44", size=12),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.22),
            hovermode="closest",
        )
        fig.update_yaxes(
            tickformat=".0%",
            range=[0, 1.24],
            tickvals=[0, 0.2, 0.4, 0.6, 0.8, 1],
            gridcolor="#E8E6DD",
        )
        fig.update_xaxes(
            type="category",
            showgrid=False,
            automargin=True,
            tickmode="array",
            tickvals=names,
            ticktext=[n.replace(" ", "<br>") for n in names],
        )
        st.plotly_chart(
            fig,
            width="stretch",
            theme=None,
            config={"displayModeBar": False},
            alt="Percentage scores for correctness, first relevant result rank, precision and recall. Exact scores are in the metrics table.",
        )
    slots, possible, hits, _ = retrieval_counts(rows)
    if slots:
        st.warning(
            f"**Benchmark limit · Maximum Precision @4 is {possible / slots:.2%}**  \n"
            f"{slots // 4} questions require evidence. Four result slots each give {slots} slots, but the reference answers allow only {possible} matching pages across those questions. "
            f"{selection} found {hits} of {possible}. Unused slots still count. The other {len(rows) - slots // 4} cases are excluded from retrieval scores.",
            icon=":material/info:",
        )
    with st.container(border=True):
        st.markdown(
            f"**Understanding the scores · {selection}**",
            help="MRR means Mean Reciprocal Rank. @4 means the first four results. Latency is measured in milliseconds (ms).",
        )
        key = st.selectbox(
            "Explore a metric",
            list(METRICS),
            index=2,
            format_func=lambda k: f"{METRICS[k][0]} ({METRICS[k][1]})",
            key="metric_guide",
            help="Choose any metric to see how it is calculated and what this result means. @4 means the first four search results.",
        )
        st.markdown(f"**{display_metric(key, m[key])}** · {interpretation(run, key)}")
        st.caption(metric_help(key))
    with st.expander("All metrics and definitions", icon=":material/table_chart:"):
        table = pd.DataFrame({k: v["metrics"] for k, v in runs.items()}).T
        st.dataframe(
            table,
            width="stretch",
            column_config={
                key: st.column_config.NumberColumn(
                    METRICS[key][0],
                    help=metric_help(key),
                    format="%.2f" if key == "ms" else "percent",
                )
                for key in METRICS
            },
        )
        for label, full, description in METRICS.values():
            st.markdown(f"**{label} · {full}** — {description}")
        st.caption(
            "These development questions include shared FAQ matches. Scores on this small set do not predict accuracy on new questions."
        )


def breakdown(run, staff):
    cases = [r for r in run["rows"] if staff or r["role"] == "customer"]
    st.markdown(
        "**Inspect a saved question**",
        help="Review the original benchmark result in rank order. This does not run a new search.",
    )
    row = st.selectbox(
        "Question for retrieval breakdown",
        cases,
        index=next((i for i, r in enumerate(cases) if len(r["sources"]) > 1), 0),
        format_func=lambda r: f"{r['id']}. {r['question']}",
        label_visibility="collapsed",
    )
    st.write(row["answer"].replace("$", "\\$"))
    st.caption(row["diagnosis"])
    if row["sources"]:
        for_label = " · ".join(
            f"{'Reciprocal rank' if k == 'mrr' else METRICS[k][0]} {display_metric(k, row[k])}"
            for k in ("mrr", "precision", "recall")
        )
        st.markdown(
            f"**{for_label}**",
            help="This question’s reciprocal rank contributes to Mean Reciprocal Rank (MRR). Precision counts distinct matches out of four slots. Recall counts the fraction of required pages found.",
        )
    else:
        st.info(
            "This question tests a clarification or refusal. It has no target pages and does not contribute to retrieval metrics."
        )
    refs = {
        f"{p.id}:{p.page}": f"{p.title} · page {p.page}"
        for p in ingest(DATA / "policies")
        if staff or p.role == "customer"
    }
    found = row["retrieved"]
    targets = set(row["sources"])
    if found:
        table = []
        for rank, ref in enumerate(found, 1):
            table.append(
                {
                    "Rank": rank,
                    "Document": refs.get(ref, ref),
                    "Expected page": "Yes" if ref in targets else "No",
                    "Cited": "Yes" if ref in row["citations"] else "No",
                }
            )
        st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
    else:
        st.caption("No documents retrieved.")
    missing = targets - set(found)
    if missing:
        st.warning(
            "Missing required pages · "
            + ", ".join(refs.get(p, p) for p in sorted(missing))
        )
    st.divider()
    st.markdown("**Question review**")
    if st.checkbox("Failed cases only"):
        cases = [r for r in cases if not r["correctness"]]
    if not cases:
        st.success("No failures in the visible cases.")
    for item in cases:
        with st.expander(("✓ " if item["correctness"] else "× ") + item["question"]):
            st.text(item["answer"])
            st.write(item["diagnosis"])
            st.caption(
                f"{item['ms']} ms · Expected {item['status']} · Sources {', '.join(item['sources']) or 'none'}",
                help="ms means milliseconds.",
            )
            if item["usage"]:
                st.json(item["usage"])
    if not staff:
        st.caption("Sign in for individual staff cases.")
