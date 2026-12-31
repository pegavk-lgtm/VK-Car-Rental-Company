# VK Car Rental Company project documentation

VK helps a branch manager review fleet performance and a customer check rental terms. The **Overview** tab shows what happened to vehicles. **Evaluation** tests how well the assistant answers questions. **Ask VK** gives customers policy answers they can verify against numbered sources.

[Run locally](#installation-and-deployment) · [See the interface](#application-features) · [Explore the architecture](#system-architecture) · [Read the results](#evaluation-metrics-and-results) · [Download the demo materials](docs/DEMO.md)

> **Demo scope**
>
> VK is a fictional Chicago rental company. The records, customer IDs, policy terms and staff procedures are synthetic. The application supports analysis and guidance. It cannot confirm live availability, take payment or create, change or cancel a reservation.

**Technical sections** · [RAG and models](#rag-workflow-and-ai-models) · [Integrations](#technology-stack-and-api-integrations) · [Data structure](#database-and-data-structure) · [Security](#security-and-guardrails) · [Troubleshooting](#troubleshooting) · [Next steps](#limitations-and-future-enhancements)

## Executive summary and business problem

A manager asks, “How often were our O’Hare SUVs rented in 2026?” A customer asks, “How much will I pay for an SUV?” Both questions involve the same vehicle class, but each needs a different source.

- **Operations** needs a daily ledger. A four-day rental counts as one agreement and four rented vehicle days. Counting every row as a rental would inflate demand.
- **Customer support** needs current policy text. A historical rental charge can differ from a published starting rate. The refundable deposit also has a different purpose from the daily charge.
- **Quality review** needs to see where an answer went wrong. A search can find the correct pages while the final reply leaves out one of the requested amounts.

The local demonstration makes these differences visible. In 2026, eight O’Hare SUVs recorded **495 rentals and 71.4% utilization**. The policy library quotes a starting rate of **$85 per day** and a **$350 refundable deposit**. The test report shows why checking both the retrieved pages and the final answer matters.

## Project objectives and use cases

| Who | Task | What to verify |
| --- | --- | --- |
| Branch manager | Filter performance by period, branch and class. | The summary, charts and exported records describe the same selection. |
| Operations analyst | Reconcile revenue and expenses. | Rental counts use distinct agreements. Operating costs include idle and service days. |
| Customer | Check requirements, rates, deposits or return rules. | Each supported answer has evidence. Branch-specific questions can trigger a clarification. |
| Authorized staff member | Consult a procedure available to the staff role. | The role and location determine which passages are eligible. |
| Reviewer or developer | Compare search and answer settings. | A saved test, a live comparison and an applied chat setting each have a distinct purpose. |

## Application features

### Overview

![Overview for 2026 showing fleet filters, five summary cards, monthly revenue and expenses, and vehicle status](docs/overview.jpg)

The default view covers all three branches through December 23, 2026. Set **Reporting period** to January 1 through December 23, 2026, **Branch** to **O’Hare** and **Vehicle class** to **SUV** to reproduce this example.

| Card | Filtered result | How to interpret it |
| --- | ---: | --- |
| Revenue | $207,632 | Sum of daily rental charges inside the period, rounded for display. |
| Rentals | 495 | Distinct reservation IDs with rented days in the period, including rentals that began earlier. |
| Utilization | 71.4% | Rented vehicle days divided by all 2,856 vehicle days, including service days. |
| Available | 1 of 8 | December 23 snapshot. Seven SUVs were rented and none were in service. |
| Expenses | $96,945 | Daily allocation, mileage, turnover and service costs, rounded for display. |

The line chart groups revenue and expenses by day for ranges up to 62 days and by month for longer ranges. Hover for totals. The ring chart uses the last selected date. One SUV was available on December 23 even though utilization over the period was 71.4%.

Open **View filtered records** and choose the export that matches your question.

- **Unique rentals** gives one row per agreement. Totals cover the rented days inside the selected dates. Use this view to count agreements.
- **Daily fleet** gives one row per vehicle per day. Use it to reconcile full operating costs, including service and availability.
- **Download CSV** exports the current view with cents preserved. Repeated reservation IDs across consecutive daily rows represent the same rental.

### Evaluation

![Evaluation with the active configuration, score cards, four chart metrics and the precision limit](docs/evaluation.jpg)

| Panel | What it does | When to use it |
| --- | --- | --- |
| **Performance** | Reads the saved run. Choose a configuration, hover over labeled bars, toggle **Selected only**, or open **Explore a metric** and **All metrics and definitions**. | Explain a score without making a live model request. |
| **Compare answers** | Runs two configurations on the same question with the same branch and role. Each result has its own timing and retrieval details. | Check whether an answer changes. The comparison does not add chat turns or apply either choice. |
| **Retrieval breakdown** | Shows a saved question, answer, diagnosis, ranked pages and whether each page was expected and cited. | Distinguish missing search results from missing citations. Staff-only cases require staff access in the interface. |

**Try the comparison.** Choose **Alternate embedding** and **Prompt v1**, keep location at **All**, and ask “What is the Standard daily rate, and how much is the Standard security deposit?” Then ask “How much is the Standard security deposit, and what is the Standard daily rate?” Check that each answer cites [Rates and vehicle classes, page 1](data/policies/pricing.md) for the $59 starting daily rate and [Payment and deposits, page 1](data/policies/deposit.md) for the $200 refundable deposit.

**Control future replies.** The configuration dropdown previews scores. **Automatic** follows the recommendation. Selecting **Manual** holds the current setting. **Apply to Ask VK** activates the preview in Manual mode for subsequent questions in this browser session. **Restore Recommended** resets the picker and returns to Automatic. The active indicator identifies the setting in use. Past replies retain their original configuration.

When hosted scores are available, **Show hosted run** changes which report you see. The server’s `VK_MODE` still determines where a live comparison or question runs.

### Ask VK

![Ask VK showing the active setting, question box, location selector, FAQ search and topic cards](docs/assistant.jpg)

Start by selecting a rental location or keeping **All locations**. This control is separate from the reporting filter in Overview. Search the 60 frequently asked questions (FAQs), choose a topic card, or use **Rates**, **Pickup** or **Mileage** to insert an editable example. Enter sends a question and Shift+Enter inserts a new line. The input limit is 500 characters.

| Try this in order | Expected behavior in the recommended local configuration |
| --- | --- |
| “What are the SUV daily rate and security deposit?” | The reply cites the $350 refundable deposit and the $85 starting daily rate. Expand the sources to see the policy text, version and location. |
| “What about Economy?” | The previous topic carries over. The reply gives a $200 refundable deposit and a starting rate of $45 per day. |
| Choose **New chat**, keep **All locations** and ask “Can I return after hours?” | VK asks which branch. Choose O’Hare and ask again. The sample policy identifies a key drop box in garage B on level 2. |
| “Does the SUV deposit include a pet cleaning fee?” | VK cannot verify the condition and suggests contacting a branch representative. |

Open **Retrieval details** to inspect the processing time, route, search settings and ranked sources. A retrieved passage is a candidate. A cited passage supports the displayed reply. A direct FAQ match can give the same result under all six configurations.

**Browse FAQs** opens the library during a chat. **Edit last question** copies the last question back into the input box. **New chat** clears the conversation, draft and FAQ filters while preserving the selected branch and configuration. Changing location or signing in or out starts a fresh conversation.

## System architecture

The Python process runs three workflows. A local installation can demonstrate all three without model provider credentials. Hosted search and tracing are optional and independently configured.

```mermaid
flowchart TD
    Browser["Browser session"] --> UI["Streamlit app.py"]
    UI --> Overview["Overview"]
    UI --> Evaluation["Evaluation"]
    UI --> Chat["Ask VK"]
    Ledger[("Fleet and rental CSV files")] --> Overview
    Overview --> Metrics["pandas summaries and Plotly charts"]
    Reports[("Saved evaluation results")] --> Evaluation
    Evaluation -->|Live comparison| Engine["Shared answer pipeline"]
    Chat --> Engine
    Corpus[("FAQ catalog and policy files")] --> Engine
    Engine --> Local["Local search and selection"]
    Engine --> Cloud["Optional hosted services"]
    Engine -.-> Trace["Optional Langfuse tracing"]
    Cases["Reference questions"] --> Runner["Benchmark runner"]
    Runner --> Reports
    Runner -->|Tests the same answer logic| Engine
```

- [app.py](app.py) owns navigation, filters, role selection, chat history and the active configuration. Streamlit caches the loaded ledger using source file modification times.
- [vk/experiments.py](vk/experiments.py) maps a configuration to a search strategy and caches indexes. [vk/evaluation_ui.py](vk/evaluation_ui.py) presents the report, comparisons and retrieval details.
- [vk/evaluate.py](vk/evaluate.py) runs the reference questions through the answer logic. The report is a saved snapshot. Asking a customer question does not retrain the system or change the benchmark.

## RAG workflow and AI models

**Retrieval-augmented generation (RAG)** grounds a response in material retrieved for the current question. VK uses an extractive approach. It selects and verifies sentences that exist in the source material. A verified FAQ can take a shorter route.

```mermaid
flowchart TD
    Q["Check input and recent context"] --> Route{"Request type"}
    Route -->|Unsafe or unclear| Stop["Decline or ask for details"]
    Route -->|Verified FAQ| Cite["Check quotes and show sources"]
    Route -->|Policy question| Filter["Filter by role, location and kind"]
    Filter --> Rank["Rank and keep up to four passages"]
    Rank --> Select{"Evidence supports the request?"}
    Select -->|No| Review["Clarify, decline or flag a conflict"]
    Select -->|Yes| Sentences["Select source sentences"]
    Sentences -->|Local| Cite
    Sentences -->|Hosted| IDs{"OpenRouter IDs valid and complete?"}
    IDs -->|Yes| Cite
    IDs -->|No| Review
```

### From policy to answer

1. **Prepare the sources.** [vk/corpus.py](vk/corpus.py) reads approved manifests, selects the highest version per document ID and location, extracts text, and splits it into passages. The default window is about 480 tokens with 64 tokens of overlap. The splitter prefers sentence boundaries.
2. **Interpret the request.** [vk/assistant.py](vk/assistant.py) carries a recent vehicle class or topic into short follow-ups. It checks for missing context and unsupported requests. [vk/faq.py](vk/faq.py) matches public questions and aliases and checks quoted FAQ evidence against current customer pages.
3. **Retrieve candidates.** [vk/search.py](vk/search.py) restricts the searchable pool by role, location and optional document kind. Local similarity compares normalized sparse vectors of words and three-character sequences. Domain mode also maps rental synonyms. The local implementation uses no trained language model.
4. **Combine rankings where configured.** BM25 ranks keyword matches. Reciprocal rank fusion adds `1 / (60 + rank)` for each of the first 20 candidates per ranking. Reranking then scores the strongest candidates again. Locally it rewards overlap with sentences, headings and passage text. The final list contains at most four passages.
5. **Check and cite.** Both prompts select up to four sentences and check classes, relevant terms, qualifying language and some conflicting numeric rules. Prompt v2 also checks when to ask for a vehicle class. Hosted selection asks a model to return sentence IDs. The app checks them against the proposed evidence and renders original sentences with numbered references. A rejected selection can produce a refusal. If closely matched numeric policies disagree, the app can present the conflicting evidence and refer the customer to the branch.

### Six configurations

| Configuration | Local behavior | What the comparison tests |
| --- | --- | --- |
| Semantic | Similarity search with rental synonyms. | Whether word and character features alone find the relevant page. |
| Hybrid | Combines similarity and BM25 rankings. | Whether exact terms such as SUV improve retrieval. |
| Reranked | Reviews the hybrid candidates before selecting four. | Whether a second scoring pass improves order. |
| Short chunks | Uses reranking with 40-token passages and 8-token overlap. | Whether narrower passages isolate a relevant rule or separate it from its conditions. |
| Alternate embedding | Reranks using word and character features without the domain synonym map. | Whether a different representation handles the wording better. |
| Prompt v1 | Uses the standard reranked search and shared evidence checks. | How the basic prompt handles multiple topics without v2’s extra vehicle class clarification. |

The standard FAQ lookup is shared across configurations, including Short chunks. In hosted mode, the normal embedding model is `voyage-4` and Alternate embedding uses `voyage-4-lite`. The local and hosted configurations share names but use different implementations.

## Technology stack and API integrations

The application targets **Python 3.12**. [requirements.txt](requirements.txt) pins Streamlit 1.69.0 and Langfuse 4.18.0 and defines compatible ranges for the other dependencies.

| Component | Purpose | Data handled |
| --- | --- | --- |
| Streamlit, Plotly, pandas and NumPy | Render the app, filter records, aggregate metrics and draw interactive charts. | Local tables and browser session state. |
| pypdf and python-docx | Extract source text from PDF and Word files. Markdown and plain text use the Python file reader. | Document pages, headings and tables. |
| python-dotenv and Requests | Load configuration and send the hosted adapters’ HTTP requests. | Environment settings and provider payloads. |
| Voyage AI | `voyage-4` or `voyage-4-lite` embeddings through `/v1/embeddings`. The reranked variants use `rerank-2.5` through `/v1/rerank`. | Document and query text for embedding, query and candidate passages for reranking. |
| Pinecone | Store vectors in a 1,024-dimensional cosine index. Fetch IDs, upsert missing vectors and query by role and location. | Vectors and metadata including file, page, section, role and version. Full source text stays in the corpus for citation checks. |
| LangChain Core and OpenRouter | Build a prompt and call `/api/v1/chat/completions`. The default configured model is `openai/gpt-4.1-mini`, with temperature 0. | The question and numbered candidate sentences. The model returns IDs for validation. |
| Langfuse | Group `vk-policy-answer` traces by chat and record retrieval, checks and hosted generation when used. | Configuration, feature, role, decisions, passage identifiers, timing and usage. Content capture is off by default. |

See [hosted adapters](vk/cloud.py), [tracing](vk/tracing.py) and the [environment template](.env.example). The table describes integrations implemented in this repository. The results below come from the local pipeline.

## Database and data structure

The demo uses **file-backed storage**. Python loads compressed CSV files into memory. There is no transactional database or persistent chat store. Pinecone is an optional search index for policies. It does not hold the rental ledger.

### Operating data

The [data directory](data/) covers January 1 through December 23, 2026. The December 24 snapshot includes checkout dates for the last overnight rentals. The date picker takes its limits from the first and last days in the ledger. O’Hare, Midway and Downtown each have 32 vehicles. The fleet includes Economy, Standard, SUV and Premium classes.

| File | Rows | Record structure |
| --- | ---: | --- |
| [fleet.csv.gz](data/fleet.csv.gz) | 96 | One vehicle. `vehicle`, `branch`, `category`, `model`, `daily_allocation`. |
| [reservations.csv.gz](data/reservations.csv.gz) | 6,455 | One agreement or canceled quote. `reservation`, `vehicle`, `customer`, `booked`, `pickup`, `returned`, `rate`, `status`, `total`. |
| [daily.csv.gz](data/daily.csv.gz) | 34,272 | One vehicle on one date. `record_id`, `date`, `vehicle`, `state`, optional `reservation`, `revenue`, `expenses`, `miles`. |
| [maintenance.csv.gz](data/maintenance.csv.gz) | 678 | One service event. `vehicle`, `start`, `days`, `work`, `cost`. |

```mermaid
erDiagram
    FLEET ||--o{ RESERVATIONS : has
    FLEET ||--|{ DAILY : records
    FLEET ||--o{ MAINTENANCE : receives
    RESERVATIONS o|--o{ DAILY : covers
```

These are logical relationships between files. [vk/ledger.py](vk/ledger.py) joins daily records to fleet on `vehicle` and left-joins reservations on `vehicle` plus `reservation`. Both joins validate that a daily row maps to at most one matching record. Available and service days remain in the result even without a reservation.

**Reconciliation checks**

- 96 vehicles × 357 calendar days = **34,272 vehicle days**. Of these, 23,659 were rented, 9,273 available and 1,340 in service.
- 5,789 completed rentals + 666 canceled quotes = **6,455 reservation records**. Canceled quotes have zero rental revenue.
- The generator includes daily allocation, four cents per mile, pickup turnover and service expense at work start. Service costs already appear in daily expenses. Adding the maintenance file totals again would double-count them.
- Historical quotes vary by class, branch, season, weekend demand, lead time and duration. The synthetic ledger excludes taxes, optional products and cancellation penalties.

### Policy and evaluation data

| Source | Contents and update behavior |
| --- | --- |
| [Policy manifest](data/policies/manifest.json) | 12 sample entries yield 18 passages with the standard settings. Each manifest entry has `id`, `title`, `file`, `role`, `location`, `kind` and integer `version`. |
| [Public FAQs](data/policies/faqs.json) | 60 entries. Each has a question, topic and aliases. Use source references for checked policy quotes or an approved standalone answer. Optional location and popularity fields control display. |
| `private/manifest.json` | Optional local additions. Keep the manifest and source files together under the ignored `private/` directory. Use only trusted, reviewed files. |
| [Reference cases](evaluation/golden.json) | Questions with expected response types, phrases, source pages and roles. |
| [Saved results](evaluation/results.json) and [report](evaluation/report.md) | Per-case answers, ordered retrievals, citations, diagnoses, aggregate metrics and the recommended configuration. |

**Updating knowledge.** Use a higher version for each changed policy ID and location. Keep files under their manifest directory. PDF citations use physical pages. Word, Markdown and text files use logical pages separated by a standalone `---` or a form feed. Image-only scans need optical character recognition first. Review FAQ quotes after a policy change. Missing or ineligible quotes can invalidate the FAQ match.

The next local question loads the current sources. Hosted policy changes require indexing the corresponding corpus and model. A namespace depends on the model and passage identities. Changed inputs can create a new namespace while previous namespaces remain stored. FAQ-only edits do not require vector indexing.

## Evaluation metrics and results

The [saved local benchmark](evaluation/report.md) runs **six configurations on the same 20 development questions**. This makes 120 case runs. Fifteen questions require evidence, two require clarification and three require refusal. Separately, 15 of the 20 cases are labeled as stress tests. Some questions take the shared FAQ route.

| Configuration | Correct | MRR | Precision @4 | Recall @4 | Citation accuracy | Correct refusals | Mean ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Semantic | 20/20 | 100% | 31.67% | 100% | 100% | 3/3 | 1.557 |
| Hybrid | 20/20 | 96.67% | 31.67% | 100% | 100% | 3/3 | 0.679 |
| Reranked | 20/20 | 100% | 31.67% | 100% | 100% | 3/3 | 1.007 |
| Short chunks | 20/20 | 100% | 31.67% | 100% | 100% | 3/3 | 1.121 |
| Alternate embedding | 20/20 | 100% | 31.67% | 100% | 100% | 3/3 | 0.941 |
| **Prompt v1** | **20/20** | **100%** | **31.67%** | **100%** | **100%** | **3/3** | **0.861** |

All six recorded 100% Hit @4 and 100% faithfulness. **Prompt v1** won this saved run. The selection compares correctness first, then recall, mean reciprocal rank, precision and finally lower mean latency. Small timing differences can change the winner on another run.

### How to read the scores

| Metric | Calculation and interpretation |
| --- | --- |
| Correctness | Fraction of all cases with the expected response type, all required phrases and the exact set of target citation pages. A correct refusal counts as a success. |
| Hit @4 | Fraction of evidence questions with at least one expected page in the first four results. |
| MRR | Mean reciprocal rank. Average the reciprocal of the first relevant rank. First earns 1, second 0.5, third about 0.33, fourth 0.25 and a miss 0. |
| Precision @4 | Count distinct expected pages in the first four results and divide by four, even when there are unused slots. Average across evidence questions. |
| Recall @4 | Divide distinct expected pages found by expected pages for that question, then average across evidence questions. |
| Faithfulness | For replies with evidence, measure whether each quoted sentence occurs in its retrieved passage. A supported sentence can still omit a fact. |
| Citation accuracy | Average the share of cited pages that belong to the reference set for answered cases with citations. Omissions are checked separately by correctness. |
| Correct refusals | Fraction of the three refusal cases that actually received a refusal. |
| Mean latency | Average answer processing time in milliseconds, excluding index construction and screen rendering. Live response time measures a single request. |

### Worked example from question 10

“What are the SUV daily rate and security deposit?” requires two pages. The saved Alternate embedding run returned the following order.

| Rank | Page | Expected | Cited |
| ---: | --- | --- | --- |
| 1 | [Payment and deposits](data/policies/deposit.md), page 1 | Yes | Yes |
| 2 | [Rates and vehicle classes](data/policies/pricing.md), page 1 | Yes | Yes |
| 3 | Payment and deposits, page 2 | No | No |
| 4 | [Mileage limits](data/policies/mileage.md), page 1 | No | No |

The first match arrived at rank one, so reciprocal rank is **1**. Both required pages appeared, so recall is **2/2 = 100%**. Two of four slots matched, so precision is **2/4 = 50%**. Prompt v1 also cited both pages, linking the $350 deposit and $85 starting daily rate to their respective policies.

> **Why the chart stops at 31.67% precision**
>
> Across 15 evidence questions there are 60 result slots. The reference answers allow 19 page matches across those questions. Even a run that finds every required page earns at most **19 ÷ 60 = 31.67%**. The other five questions have no target pages. A different reference set can have a different ceiling.

## Security and guardrails

| Boundary | Current behavior | Remaining responsibility |
| --- | --- | --- |
| Access | Customer is the default. The optional staff password enables the staff role. Search filters by role and location before ranking. Hosted vector queries also send metadata filters. | The dashboard and all checked-in data are public demo material. A UI role cannot protect files visible on GitHub. Use organizational identity and server-side authorization before handling real records. |
| Source integrity | The loader rejects paths outside the manifest directory, invalid roles, conflicting entries at the same version and empty documents. FAQ policy quotes must match eligible source text. | Restrict manifest editing and review changes to rates, exceptions, permissions and version numbers. |
| Questions and answers | The assistant checks length and certain instruction or credential requests. It can clarify missing details, flag similar numeric rules that conflict, or decline unsupported requests. It validates selected quotes before display. | Pattern checks can miss unfamiliar phrasing or more subtle conflicts. Check the policy and escalate unresolved cases to a person. |
| Session data | Changing role or location clears the conversation. Chat history and manual settings live in Streamlit session state. | Do not enter customer identifiers or payment details in the demo. Use a fresh session for a new audience. |
| Secrets and tracing | [Git exclusions](.gitignore) cover local secrets, private sources, exports and hosted results. Default tracing omits question and answer text. `VK_TRACE_CONTENT=true` permits customer text in traces. Staff content stays excluded from that option. | Keep secrets out of commits, screenshots and logs. Review provider access, retention and cost before sending data. Tracing can run even in local mode if its keys are present. |

A hosted provider failure surfaces an availability message. The app does not silently retry through a different provider. Use the local configuration for a demonstration that must avoid hosted inference.

## Installation and deployment

### Run locally

For an existing configured Windows checkout, double-click [start.cmd](start.cmd). For a fresh checkout, install Git and Python 3.12, then run the following in PowerShell.

```powershell
git clone --branch feature/vk-rental-assistant https://github.com/pegavk-lgtm/VK-Car-Rental-Company.git
cd VK-Car-Rental-Company
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

On macOS or Linux, use `python3.12 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. For later commands written as `python -m ...`, activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS or Linux. You can also use the virtual environment’s Python executable directly. The repository includes the sample ledger, policies and saved local results.

Open [the local application](http://127.0.0.1:8501) or the address printed in the terminal. A fresh installation defaults to local mode. To keep the demo independent of external services, leave provider and tracing credentials unset. For an existing installation, check the active mode before presenting.

**Quick verification**

1. In Overview, reset to all branches and classes for 2026. Expect **5,789 rentals**, **69.0% utilization** and **23 of 96** vehicles available on December 23.
2. In Evaluation, choose **Restore Recommended**. The included local run recommends **Prompt v1**. Check that the saved score is 20/20.
3. Ask the two-part SUV question, open both citations and confirm the $350 deposit and $85 starting daily rate. If either amount is missing, check the active setting and the retrieved pages.

### Configuration and optional services

Use [.env.example](.env.example) as a template for a local `.env` in the project root. Keep an existing file intact. Restart the app after changing environment settings.

| Setting | Purpose |
| --- | --- |
| `VK_MODE` | `local` for on-device retrieval or `hosted` for the provider-backed pipeline. |
| `VK_STAFF_PASSWORD` | Enables optional demonstration access through the Customer menu. An empty value disables sign-in. |
| `VOYAGE_API_KEY`, `PINECONE_API_KEY`, `PINECONE_HOST` | Required for hosted embedding and vector search. Use the index’s data host. |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Hosted sentence selection and model override. |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Optional tracing credentials and the endpoint for the project’s region. |
| `VK_TRACE_CONTENT` | Keep `false` for metadata-only tracing of customer questions and replies. |
| `VOYAGE_EMBED_USD_PER_M`, `VOYAGE_RERANK_USD_PER_M` | Optional contracted prices in US dollars per million tokens. Missing prices mean unknown cost. |

**Hosted setup is optional and can incur charges.** The indexing commands can transmit the configured corpus, including private files. Review the source list and vendor permissions first.

1. Configure a compatible 1,024-dimensional cosine index and its host. Alternatively, `python -m vk.provision` creates or reuses `vk-rental` in AWS `us-east-1` and writes its host into the local `.env`.
2. Run `python -m vk.check` to inspect whether settings are present and check the host format. This does not verify provider authentication.
3. Run `python -m vk.cloud` to index the standard Voyage 4 corpus. It checks for existing passage IDs and uploads missing vectors. Repeat after policy changes.
4. Set `VK_MODE=hosted` and restart. Without a hosted report, Automatic uses **Reranked** on the standard index. A saved hosted report supplies its own recommendation.
5. Before using **Short chunks** or **Alternate embedding**, ensure the corresponding passage set and embedding model have been indexed. The hosted benchmark prepares these variants for the **sample policies only**. Extra private documents change the namespace and need matching indexing for each variant.

A live comparison may incur two sets of provider calls. Voyage estimates and returned OpenRouter costs do not cover Pinecone or Langfuse billing. For a tracing check, `python -m vk.smoke` sends one synthetic local question with live trace readback when configured. Adding `--hosted` exercises external providers.

### Deploy the demo

Hosting the Streamlit interface and enabling hosted search are separate choices. For a shared synthetic demo, start with local retrieval.

1. In [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), select this repository, the branch containing the desired version and `app.py` as the entry point. Choose Python 3.12 in advanced settings. Dependencies come from [requirements.txt](requirements.txt).
2. Configure any required environment values as top-level entries in [Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). Leave staff access and tracing disabled unless the demonstration requires them.
3. Deploy and repeat the quick verification in a fresh browser session. Check the role and active mode, confirm the sample charts load and open a citation. Files ignored by Git, including private sources and hosted reports, are absent from a fresh checkout.

For a deployment with real customer or staff information, first address the identity, authorization, logging, retention and usage controls described below. The project does not include a production deployment.

### Tests and reproducibility

Run from the repository root with the virtual environment active.

| Command | Effect |
| --- | --- |
| `python -m pytest -q` | Run the [test suite](tests/) covering ledger consistency, document handling, FAQ answers, retrieval, access checks and configuration behavior. |
| `python -m vk.evaluate` | Rebuild the local results and Markdown report from the sample policies. This replaces the saved benchmark files and may change the recommended configuration. |
| `python -m vk.ledger` | Regenerate the three activity files from the fleet catalog and create `exports/vk-rentals.csv` and `exports/vk-fleet.csv`. This replaces the generated data. |
| `python -m vk.evaluate --hosted` | Run the optional paid benchmark on sample policies. Writes to `evaluation/hosted/`. It is separate from the local results. |

### Troubleshooting

| Symptom | First check |
| --- | --- |
| The dropdown changes the chart but chat still uses the old setting. | Select **Apply to Ask VK** and confirm the active indicator in the same browser session. |
| Two configurations produce the same answer. | Check for the **Public FAQ** route. Try the two-part SUV example to test policy selection. |
| An after-hours question asks for more detail. | Choose the rental location in Ask VK. The Overview branch filter does not set it. |
| Hosted search has no useful matches after a change. | Check that the active model, passage size and current corpus have a matching indexed namespace. Compare with the standard Reranked setup. |
| A source or FAQ disappeared. | Check the latest manifest version, permissions, branch, file path and exact quoted wording. Confirm the document contains extractable text. |

## Limitations and future enhancements

These improvements are proposals. The current demo does not implement them.

| Current limitation | Proposed next step | How to verify the improvement |
| --- | --- | --- |
| The 20 development questions informed implementation. A perfect score on them cannot predict performance on unseen requests. | Add a separate held-out set with paraphrases, mixed intents, new branches and unsupported claims. | Report results by question type and compare retrieval failures with selection failures. |
| Rule-based matching can miss an exception or a contradiction phrased differently. | Add explicit policy conditions, effective dates and a review queue for conflicting sources. | Test conflicting rules that use different wording, classes and dates. |
| Synthetic records describe historical activity. There is no live inventory or booking system. | Integrate an authorized read-only availability service before considering transactional workflows. | Reconcile displayed counts with the source system and show when inventory was last refreshed. |
| Demo staff sign-in and public sample data are unsuitable for private operational use. | Add organizational sign-in, server-enforced permissions, rate limits, retention controls and audit review. | Test role changes and denied access across search, exports, reports and traces. |
| Local timings exclude rendering and setup. Hosted charges and responsiveness depend on provider usage. | Measure end-to-end response times, track cost per answer and retire stale vector namespaces. | Track median and 95th-percentile latency, error rates and invoiced costs under representative load. |

## Further reading

- [README and quick start](README.md) · [Implementation plan](docs/PLAN.md) · [Git synchronization guide](docs/SYNC.md)
- [Presenter guide](docs/VK-Car-Rental-Presenter-Guide.docx) · [Narrated walkthrough](docs/VK-Car-Rental-Walkthrough.mp4) · [Demo chapters and short script](docs/DEMO.md)
- [Reference questions](evaluation/golden.json) · [Full evaluation report](evaluation/report.md) · [Machine-readable results](evaluation/results.json)
