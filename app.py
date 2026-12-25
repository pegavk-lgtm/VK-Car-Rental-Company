"""VK Car Rental Company | Streamlit entry point."""

import base64
import hmac
import json
import os
from datetime import date
from uuid import uuid4

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

from vk import ROOT
from vk.assistant import ask, contextualize
from vk.corpus import ingest
from vk.faq import browse, load_faqs, match_faq, suggestions
from vk.ledger import (
    BRANCHES,
    daily_records,
    export_csv,
    load,
    summarize,
    unique_rentals,
)
from vk.search import Index
from vk.tracing import Monitor

load_dotenv(ROOT / ".env")
st.set_page_config(page_title="VK Car Rental Company", page_icon="🚙", layout="wide")
ASSETS = ROOT / "assets"
EVERGREEN, CRANBERRY, GOLD = "#096247", "#BC2745", "#BF8420"
hosted = os.getenv("VK_MODE") == "hosted"
st.html("<style>" + (ASSETS / "style.css").read_text() + "</style>")
ss = st.session_state
ss.setdefault("staff", False)
ss.setdefault("session", str(uuid4()))
ss.setdefault("history", [])


@st.cache_data(max_entries=1)
def ledger(revision):
    return load()


@st.cache_resource
def build_index(hosted, model, chunks):
    if hosted:
        from vk.cloud import Cloud

        return Index(chunks, "voyage-4", Cloud(chunks))
    return Index(chunks, model)


def reset():
    ss.history = []
    ss.ask_vk_input = ""
    ss.pop("failed_question", None)
    ss.pop("focus_question", None)
    ss.pop("show_answer", None)
    ss.faq_topic = "All topics"
    ss.faq_search = ""
    ss.session = str(uuid4())


def authenticate():
    key = os.getenv("VK_STAFF_PASSWORD")
    if not key:
        st.info(
            "Staff access is disabled. Configure VK_STAFF_PASSWORD in the private environment file."
        )
    elif ss.staff:
        if st.button("Sign out"):
            ss.staff = False
            reset()
            st.rerun()
    else:
        with st.form("staff-auth", clear_on_submit=True):
            pw = st.text_input("Staff password", type="password")
            if st.form_submit_button("Sign in"):
                if hmac.compare_digest(key.encode(), pw.encode()):
                    ss.staff = True
                    reset()
                    st.rerun()
                else:
                    st.error("Sign-in failed.")


left, mid, right = st.columns([3.15, 4.35, 1.95], vertical_alignment="center")


def svg_image(raw, alt=""):
    src = base64.b64encode(raw.encode()).decode()
    return f'<img alt="{alt}" src="data:image/svg+xml;base64,{src}">'


with left:
    st.html(
        '<div class="brand">'
        + svg_image((ASSETS / "vk.svg").read_text(), "VK")
        + "<span>Car Rental Company</span></div>"
    )
with mid:
    view = (
        st.segmented_control(
            "Navigation",
            ["Overview", "Evaluation", "Ask VK"],
            default="Overview",
            key="nav",
            label_visibility="collapsed",
        )
        or "Overview"
    )
with right:
    with st.popover(
        "Staff" if ss.staff else "Customer",
        icon=":material/account_circle:",
        width="stretch",
    ):
        authenticate()
role = "staff" if ss.staff else "customer"
results = json.loads((ROOT / "evaluation/results.json").read_text(encoding="utf8"))
config = results["runs"][results["best"]]["config"]


def hero(title, tag, subtitle):
    image = base64.b64encode((ASSETS / "holiday.svg").read_bytes()).decode()
    st.html(f"""<style>.hero{{background-image:url(data:image/svg+xml;base64,{image})}}</style>
    <div class="hero"><b>{tag}</b><h1>{title}</h1><p>{subtitle}</p></div>""")


ICONS = [
    "M12 2v20M17 6H9a4 4 0 0 0 0 8h6a3 3 0 0 1 0 6H6",
    "M3 6h18v14H3zM7 3v6m10-6v6M3 11h18M8 15h3",
    "M3 20v-6h4v6zM10 20V9h4v11zM17 20V4h4v16z",
    "M3 17V10l3-6h12l3 6v7H3zm0-7h18M6 14h2m8 0h2M5 18v2m14-2v2",
    "M4 3h16v18l-4-2-4 2-4-2-4 2zM8 8h8m-8 4h8m-8 4h4",
]


QUALITY_ICONS = [
    "M9 12l2 2 5-5M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
    "M9 9l6 6m0-6-6 6M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
    "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 12h.1",
    "M10 2h4m-2 0v3m7 1 2-2M12 9v5l3 1M21 14a9 9 0 1 1-18 0 9 9 0 0 1 18 0",
]


def tiles(values, icons=ICONS):
    for i, (col, (label, value, detail)) in enumerate(
        zip(st.columns(len(values)), values, strict=True)
    ):
        icon = svg_image(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{CRANBERRY}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"><path d="{icons[i]}"/></svg>'
        )
        col.html(
            f'<div class="tile">{icon}<label>{label}</label><strong>{value}</strong><small>{detail}</small></div>'
        )


def title(text, desc=""):
    st.html(f'<div class="section">{text}</div><div class="note">{desc}</div>')


def chart(fig, height=285):
    fig.update_layout(
        height=height,
        margin=dict(l=12 if fig.data[0].type == "pie" else 58, r=10, t=10, b=12),
        font=dict(family="Arial", color="#445D52", size=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.14, x=0.5, xanchor="center"),
        hovermode="x unified",
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


def overview():
    hero(
        "Fleet overview",
        "VK  /  HOLIDAY EDITION",
        "Rental performance across the Chicago area",
    )
    df = ledger(
        tuple(
            (ROOT / "data" / f"{name}.csv.gz").stat().st_mtime_ns
            for name in ("daily", "fleet", "reservations")
        )
    )
    a, b, c = st.columns([1.1, 1, 1])
    dates = a.date_input(
        "Reporting period",
        (date(2025, 1, 1), date(2025, 12, 31)),
        min_value=date(2024, 1, 1),
        max_value=date(2025, 12, 31),
        format="MM/DD/YYYY",
    )
    branch = b.selectbox("Branch", ["All branches"] + BRANCHES)
    category = c.selectbox(
        "Vehicle class", ["All classes"] + sorted(df.category.unique())
    )
    if len(dates) != 2:
        st.info("Select the last day of the reporting period.")
        return
    df = df[df.date.between(*map(pd.Timestamp, dates))]
    if branch != "All branches":
        df = df[df.branch == branch]
    if category != "All classes":
        df = df[df.category == category]
    k = summarize(df)
    end = dates[1].strftime("%b %d, %Y")
    tiles(
        [
            ("Revenue", f"${k['revenue']:,.0f}", "Rental charges"),
            ("Rentals", f"{k['rentals']:,}", "Active in period"),
            ("Utilization", f"{k['utilization']:.1%}", "Rented vehicle days"),
            ("Available", f"{k['available']} / {k['fleet']}", f"On {end}"),
            ("Expenses", f"${k['expenses']:,.0f}", "Operating costs"),
        ]
    )
    finance, fleet = st.columns([1.8, 1])
    with finance.container(border=True, key="revenue"):
        short = (dates[1] - dates[0]).days < 62
        title(
            "Revenue and expenses",
            "Daily totals in USD" if short else "Monthly totals in USD",
        )
        grouped = df.groupby(pd.Grouper(key="date", freq="D" if short else "MS"))[
            ["revenue", "expenses"]
        ].sum()
        fig = go.Figure()
        for key, color in [("revenue", EVERGREEN), ("expenses", CRANBERRY)]:
            fig.add_scatter(
                x=grouped.index,
                y=grouped[key],
                name=key.title(),
                mode="lines+markers",
                line=dict(
                    width=3, color=color, dash="solid" if key == "revenue" else "dash"
                ),
                marker=dict(size=7, symbol="circle" if key == "revenue" else "diamond"),
                hovertemplate="$%{y:,.0f}",
                fill="tozeroy" if key == "revenue" else None,
                fillcolor="rgba(9,98,71,.08)",
            )
        fig.update_yaxes(
            gridcolor="#E8E6DD", rangemode="tozero", tickprefix="$", tickformat="~s"
        )
        fig.update_xaxes(
            showgrid=False, tickformat="%b %d" if short else "%b '%y", nticks=8
        )
        chart(fig)
    with fleet.container(border=True, key="fleet"):
        title("Fleet status", "Vehicle count on " + end)
        fig = go.Figure(
            go.Pie(
                values=[
                    k["fleet"] - k["available"] - k["service"],
                    k["available"],
                    k["service"],
                ],
                labels=["Rented", "Available", "Service"],
                hole=0.73,
                sort=False,
                marker=dict(
                    colors=[EVERGREEN, GOLD, CRANBERRY],
                    line=dict(color="white", width=3),
                ),
                textinfo="none",
                hovertemplate="%{label} · %{value}<extra></extra>",
            )
        )
        fig.add_annotation(
            x=0.5,
            y=0.5,
            text=f"<b>{k['fleet']}</b><br><span style='font-size:13px'>Vehicles</span>",
            font=dict(size=26, color="#123E30"),
            showarrow=False,
        )
        chart(fig)
    with st.expander(
        "View filtered records", key="records", on_change="rerun"
    ) as panel:
        if panel.open:
            view_mode = st.segmented_control(
                "Record type",
                ["Unique rentals", "Daily fleet"],
                default="Unique rentals",
                key="record_type",
            )
            if view_mode == "Daily fleet":
                rows = daily_records(df)
                detail = "One row per vehicle per day. Multi-day rentals share a reservation number."
                filename = "vk-fleet.csv"
            else:
                rows = unique_rentals(df)
                detail = "One row per rental. Totals cover rented days within the selected dates."
                filename = "vk-rentals.csv"
            st.caption(f"{len(rows):,} records · {detail}")
            st.dataframe(
                rows,
                hide_index=True,
                height=320,
                alt=detail,
                column_config={
                    key: st.column_config.NumberColumn(key.title(), format="dollar")
                    for key in ("rate", "revenue", "expenses")
                    if key in rows
                },
            )
            st.download_button(
                "Download CSV",
                export_csv(rows),
                filename,
                "text/csv",
                on_click="ignore",
            )
    st.caption("Synthetic operating data · January 2024 through December 2025")


def render_reply(reply):
    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        st.markdown(":green[**Ask VK**]")
        st.write(reply.message.replace("$", "\\$"))
        for i, (p, _s) in enumerate(reply.evidence, 1):
            ref = f"FAQ {p.page}" if p.kind == "faq" else f"p. {p.page}"
            with st.expander(f"[{i}] {p.title} · {ref}", icon=":material/description:"):
                st.markdown(f"**{p.section}**")
                st.text(p.body)
                st.caption(f"{p.file} · Version {p.version} · {p.location}")
        if ss.staff:
            count = len(reply.retrieved)
            st.caption(
                f"{reply.status.title()} · {reply.ms:,.1f} ms · {count} {'passage' if count == 1 else 'passages'} reviewed"
            )


TOPIC_ICONS = {
    "Getting started": "badge",
    "Reservations": "calendar_month",
    "Rates and payments": "credit_card",
    "Vehicles and extras": "directions_car",
    "Driving and mileage": "route",
    "Protection and help": "health_and_safety",
    "Returns and billing": "receipt_long",
}


def change_topic(topic="All topics"):
    ss.faq_topic = topic
    ss.faq_search = ""


def faq_browser(items, branch):
    visible = [i for i in items if branch == "All" or i.available(branch)]
    topics = list(dict.fromkeys(i.topic for i in visible))
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.subheader("Frequently asked questions", anchor=False, width="stretch")
        search = st.text_input(
            "Search FAQs",
            placeholder="Search FAQs",
            key="faq_search",
            icon=":material/search:",
            type="search",
            live=True,
            max_chars=120,
            label_visibility="collapsed",
            width=280,
        )
        topic = st.selectbox(
            "FAQ topic",
            ["All topics", *topics],
            key="faq_topic",
            label_visibility="collapsed",
            icon=":material/tune:",
            width=215,
        )
    questions = browse(visible, branch, topic, search)
    if search.strip() or topic != "All topics":
        with st.container(horizontal=True, vertical_alignment="center"):
            n = len(questions)
            st.markdown(
                f"**{n} {'question' if n == 1 else 'questions'}** · {topic}",
                width="stretch",
            )
            st.button(
                "Clear filters",
                icon=":material/close:",
                on_click=change_topic,
                type="tertiary",
            )
        if not questions:
            st.info(
                "No matching FAQs. Try a shorter phrase, clear the filters or ask your question in chat."
            )
        with st.container(border=bool(questions), gap="xxsmall"):
            for question in questions:
                if st.button(
                    question,
                    key=f"faq_{question}",
                    icon=":material/arrow_forward:",
                    type="tertiary",
                ):
                    return question
        return None

    # Keep the most useful questions visible without a nested scrolling list.
    sections = []
    popular = [i for i in visible if i.popular][:3]
    roadside = [
        item
        for keyword in ("roadside assistance", "flat tire", "locked out")
        if (item := match_faq(keyword, visible, branch))
    ]
    if popular:
        sections.append(("Popular questions", "star", popular))
    if roadside:
        sections.append(("Roadside help", "car_repair", roadside))
    shown = {i.question for i in popular + roadside}
    for name in topics:
        rows = [i for i in visible if i.topic == name]
        rows.sort(key=lambda item: (item.question in shown, not item.popular))
        sections.append((name, TOPIC_ICONS.get(name, "help"), rows))
    grid = st.grid(columns="auto", min_column_width=380)
    for name, icon, rows in sections:
        card = grid.card(f":red[:material/{icon}:]  {name}", elevated=True)
        if name in topics:
            card.header_extras.button(
                f":green[View all {len(rows)}]",
                key=f"more_{name}",
                on_click=change_topic,
                args=(name,),
                type="tertiary",
                icon=":material/chevron_right:",
                icon_position="right",
            )
        with card.container(gap="xxsmall"):
            for item in rows[:3]:
                question = item.question
                if st.button(
                    question,
                    key=f"{'faq' if name in topics else 'featured'}_{question}",
                    icon=":material/arrow_forward:",
                    type="tertiary",
                ):
                    return question
    return None


def choose_branch():
    return st.selectbox(
        "Rental location",
        ["All"] + BRANCHES,
        key="ask_branch",
        format_func=lambda name: "All locations" if name == "All" else name,
        icon=":material/location_on:",
        label_visibility="collapsed",
        on_change=reset,
        width=190,
        persist_state="session",
    )


def follow_ups(items, branch):
    last, reply = ss.history[-1]
    asked = {q for q, _ in ss.history}
    if reply.status == "answer":
        current = match_faq(last, items, branch)
        if current:
            asked.add(current.question)
        candidates = [
            item
            for item in items
            if item.available(branch) and item.question not in asked
        ]
        if current:
            candidates = [item for item in candidates if item.topic == current.topic]
        ranked = suggestions(last, candidates, branch)
        if current:
            ranked.extend(
                item.question for item in candidates if item.question not in ranked
            )
        label = "Related questions"
    elif reply.status in {"refuse", "clarify"}:
        ranked = suggestions(last, items, branch) or [
            item.question for item in items if item.popular and item.available(branch)
        ]
        label = "Try one of these questions"
    else:
        return None
    if ranked:
        st.caption(label)
        with st.container(horizontal=True, gap="xsmall"):
            for question in ranked[:2]:
                if st.button(
                    question,
                    key=f"suggest_{question}",
                    icon=":material/arrow_forward:",
                    icon_position="right",
                ):
                    return question
    return None


def start_chat():
    reset()
    ss.focus_question = True
    st.toast("New chat started", icon=":material/chat_bubble_outline:")


def write_draft(question):
    # Streamlit populates the field without submitting this message.
    ss.ask_vk_input = question
    ss.focus_question = True
    ss.pop("failed_question", None)


def question_box():
    chatting = bool(ss.history)
    if failed := ss.pop("failed_question", None):
        write_draft(failed)
        st.warning(
            "We couldn't load the answer. Your question is ready to edit or resend."
        )
    prompt = st.chat_input(
        "Ask a follow-up or another rental question…"
        if chatting
        else "Ask a question, like “How much is the SUV deposit?”",
        key="ask_vk_input",
        max_chars=500,
        height=68 if chatting else 82,
        submit_mode="disable",
    )
    if ss.pop("focus_question", False):
        # Only focus after a deliberate edit or reset. Streamlit has no chat
        # autofocus option. This static script never embeds a user's message.
        st.html(
            """<script>
        requestAnimationFrame(() => {
          const box = document.querySelector(".st-key-ask_vk_input textarea");
          if (!box) return;
          box.focus({preventScroll: true});
          box.setSelectionRange(box.value.length, box.value.length);
          box.scrollIntoView({block: "center", behavior: "instant"});
        });
        </script>""",
            unsafe_allow_javascript=True,
        )
    if chatting:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.button(
                "New chat",
                icon=":material/add_comment:",
                type="primary",
                key="new_chat",
                on_click=start_chat,
                help="Clear this conversation and keep the rental location.",
            )
            st.button(
                "Edit last question",
                icon=":material/edit:",
                key="edit_last",
                on_click=write_draft,
                args=(ss.history[-1][0],),
                help="Copy your last question into the box to revise and send again.",
            )
    else:
        with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
            for label, icon, question in (
                ("Rates", "payments", "What is the SUV daily rate and deposit?"),
                ("Pickup", "location_on", "Which documents do I need at pickup?"),
                ("Mileage", "route", "Is mileage unlimited?"),
            ):
                st.button(
                    label,
                    key=f"draft_{label}",
                    icon=f":material/{icon}:",
                    on_click=write_draft,
                    args=(question,),
                    help="Load this example to edit before sending.",
                )
            st.caption("Enter to send · Shift + Enter for a new line", width="content")
    return prompt.strip() if prompt else None


def reveal_answer():
    # A pinned composer takes up part of the viewport. Move the latest
    # exchange into view once, without moving readers on later reruns.
    st.html(
        """<script>
        requestAnimationFrame(() => requestAnimationFrame(() => {
          const turn = document.querySelector(".st-key-latest_turn");
          const box = document.querySelector(".st-key-ask_vk_input");
          if (!turn || !box) return;
          const rect = turn.getBoundingClientRect();
          if (rect.top < 0 || rect.bottom > box.getBoundingClientRect().top - 20) {
            turn.scrollIntoView({block: "start", behavior: "instant"});
          }
        }));
        </script>""",
        unsafe_allow_javascript=True,
    )


def assistant():
    try:
        docs = tuple(ingest())
        items = load_faqs(docs)
    except (OSError, ValueError, KeyError):
        st.error(
            "Unable to load VK policies or FAQs. Check the document manifest and FAQ file."
        )
        return
    choice = None
    if not ss.history:
        left, right = st.columns([1.24, 1], vertical_alignment="center", gap="medium")
        with left:
            st.badge("Ask VK", icon=":material/auto_awesome:", color="green")
            st.title("How can we :red[help?]", anchor=False)
            typed = question_box()
            with st.container(horizontal=True, vertical_alignment="center"):
                branch = choose_branch()
                st.caption("Demo policies · Keep personal details private.")
        right.image(str(ASSETS / "ask-vk.svg"), alt="", width="stretch")
        choice = faq_browser(items, branch)
    else:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader(
                "Ask VK", icon=":material/auto_awesome:", anchor=False, width="stretch"
            )
            branch = choose_branch()
        with st.expander(
            "Browse FAQs", icon=":material/menu_book:", key=f"browse_{len(ss.history)}"
        ):
            choice = faq_browser(items, branch)
        st.caption(
            "Demo policies · Keep personal details private. Changing location starts a new chat."
        )
        for i, (question, reply) in enumerate(ss.history):
            with st.container(
                key="latest_turn" if i == len(ss.history) - 1 else f"turn_{i}"
            ):
                with st.chat_message("user", avatar=":material/person:"):
                    st.text(question)
                render_reply(reply)
        if not choice:
            choice = follow_ups(items, branch)
        with st.bottom.container(gap="xsmall"):
            typed = question_box()
        if ss.pop("show_answer", False):
            reveal_answer()
    q = choice or typed
    if q:
        with st.spinner("Checking policy documents…"):
            try:
                # Public FAQ lookups work even when hosted credentials are unavailable.
                query = q if choice else contextualize(q, ss.history)
                use_cloud = hosted and match_faq(query, items, branch) is None
                index = build_index(use_cloud, config[3], docs)
                reply = ask(
                    index,
                    query,
                    role,
                    branch,
                    mode="rerank" if use_cloud else config[0],
                    monitor=Monitor.configured(ss.session),
                )
            except Exception:
                ss.failed_question = q
                st.rerun()
        ss.history.append((q, reply))
        ss.show_answer = True
        st.rerun()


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
    )
    _, description = CONFIGURATION_GUIDE.get(
        selected, (selected, "View the saved results for this configuration.")
    )
    if hosted_run and selected == "Alternate embedding":
        description = "Uses Voyage 4 Lite to compare the meaning of questions and policy passages, with the same reranking step."
    elif hosted_run and selected == "Prompt v1":
        description = "Uses simpler instructions to select sentences, which can miss details in a question with several parts."
    st.markdown(description)
    return selected


def evaluation():
    st.subheader("Assistant evaluation", icon=":material/ac_unit:", anchor=False)
    st.caption(
        "Compare saved results for 20 sample questions, including 15 stress tests. Your selection only changes this report."
    )
    dataset = results
    hosted_path = ROOT / "evaluation/hosted/results.json"
    hosted_run = hosted_path.exists() and st.toggle("Show hosted run")
    if hosted_run:
        dataset = json.loads(hosted_path.read_text(encoding="utf8"))
    runs = dataset["runs"]
    selection = configuration_picker(runs, dataset["best"], hosted_run)
    run = runs[selection]
    m = run["metrics"]
    rows = pd.DataFrame(run["rows"])
    tiles(
        [
            ("Correct", f"{rows.correctness.sum()} / 20", "Expected outcome"),
            ("Failed", str(20 - rows.correctness.sum()), "Review cases below"),
            ("Recall @4", f"{m['recall']:.1%}", "Reference pages"),
            ("Mean latency", f"{m['ms']:.2f} ms", "Per question"),
        ],
        icons=QUALITY_ICONS,
    )
    with st.container(border=True, key="comparison"):
        title("Configuration comparison", "Retrieval and answer quality")
        fig = go.Figure()
        for key, color, label in [
            ("correctness", EVERGREEN, "Correctness"),
            ("mrr", CRANBERRY, "MRR"),
            ("precision", GOLD, "Precision @4"),
        ]:
            fig.add_bar(
                name=label,
                x=list(runs),
                y=[v["metrics"][key] for v in runs.values()],
                marker_color=color,
                marker_pattern_shape="/" if key == "mrr" else "",
            )
        fig.update_yaxes(tickformat=".0%", range=[0, 1.06], gridcolor="#E8E6DD")
        chart(fig, 315)
    st.dataframe(
        pd.DataFrame({k: v["metrics"] for k, v in runs.items()}).T.round(4),
        width="stretch",
    )
    st.caption(
        "Faithfulness measures exact quote support. Precision divides relevant pages by four results. Most questions require only one page."
    )
    title("Question review")
    if st.checkbox("Failed cases only"):
        rows = rows[rows.correctness == 0]
    if rows.empty:
        st.success("All 20 outcomes matched for this configuration.")
    for row in rows.to_dict(orient="records"):
        if row["role"] == "staff" and not ss.staff:
            continue
        with st.expander(("✓ " if row["correctness"] else "× ") + row["question"]):
            st.text(row["answer"])
            st.write(row["diagnosis"])
            st.caption(
                f"{row['ms']} ms · Expected {row['status']} · Sources {', '.join(row['sources']) or 'none'}"
            )
            if row["usage"]:
                st.json(row["usage"])
    if not ss.staff:
        st.caption("Sign in for individual staff cases.")


{"Overview": overview, "Evaluation": evaluation, "Ask VK": assistant}[view]()
