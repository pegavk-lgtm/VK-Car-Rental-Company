# VK Car Rental Company

A Streamlit demonstration of fleet analytics and policy search for a fictional Chicago rental company. The data, staff procedures, rates and support details are synthetic.

**[Project documentation](PROJECT_DOCUMENTATION.md)** · [Presenter guide](docs/VK-Car-Rental-Presenter-Guide.docx) · [Narrated walkthrough](docs/VK-Car-Rental-Walkthrough.mp4)

![Fleet dashboard](docs/overview.jpg)

[Assistant](docs/assistant.jpg) · [Evaluation dashboard](docs/evaluation.jpg) · [Mobile](docs/mobile.jpg) · [Architecture and data flow](docs/PLAN.md) · [20-question report](evaluation/report.md) · [Demo chapters and script](docs/DEMO.md)

## Start locally

Use Python 3.12. The checked-in dataset and local assistant work without keys.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On Windows, double-click `start.cmd` for a configured installation or use it with uv on PATH. In a fresh shell activate the environment before running the module commands below. For macOS or Linux use `python3 -m venv .venv` and `source .venv/bin/activate`.

Choose **Overview** to filter by date, location and class. Under **Ask VK**, try “What is the SUV daily rate and deposit?” Then ask “What about Economy?” Open the numbered evidence panels to check the source text. **Evaluation** reads the most recent saved benchmark. No paid request is needed to view the results.

### Evaluate and compare configurations

**Evaluation** opens the saved report. Selecting a configuration previews its scores. **Apply to Ask VK** switches this browser session to Manual for subsequent questions. Switching to Manual alone holds the current configuration. **Restore Recommended** returns to Automatic and resets the selector. Starting a new chat keeps this choice. Each answer retains the configuration that produced it.

- **Performance** shows percentages for correctness, Mean Reciprocal Rank (MRR), Precision @4 and Recall @4. Hover over a bar or a table header, or use **Explore a metric** for definitions and a score interpretation. **Selected only** enlarges one configuration.
- **Compare answers** runs two configurations for one question, location and access level without applying either or adding a chat message. Try the default SUV question against Prompt v1. The shared FAQ lookup may give identical answers. Timing covers answer processing, excluding index setup and rendering.
- **Retrieval breakdown** shows the selected saved case, its expected pages, retrieved order, citations and missing references. Individual staff cases require staff access. Precision uses four slots for each of 15 evidence questions. Only 19 pages can count across those 60 slots, so this benchmark's maximum average Precision @4 is 31.67%.

The local runtime uses the saved local recommendation. In hosted mode the hosted recommendation takes priority. Without a saved hosted run, Automatic uses Reranked on the standard Voyage 4 index. Switching the report between local and hosted scores never changes the runtime provider. Hosted Short chunks and Alternate embedding require their corresponding indexed namespaces. Each live hosted comparison can incur charges for both runs. Langfuse traces include configuration and feature metadata when tracing is enabled.

### Ask VK FAQs

Type up to 500 characters in the question box. **Rates**, **Pickup** and **Mileage** fill in editable examples. Send with the arrow or Enter. Shift+Enter inserts a line break.

Pick a question from a topic card for an immediate answer. **Roadside help** links to breakdown, flat tire and lockout guidance. **Search FAQs** filters as you type. Choose **View all** on a card to see the full topic and **Clear filters** to return to the cards.

In a conversation, open a numbered source to check the answer, choose a related question or type a follow-up. **Browse FAQs** opens the library in the same chat. **Edit last question** copies your last question into the box to revise and send again. **New chat** clears the current conversation, draft and filters while keeping your selected branch. Changing the rental location also starts a fresh chat.

The [public FAQ library](data/policies/faqs.json) uses original, fictional VK guidance. The [Enterprise FAQs](https://www.enterprise.com/en/car-rental-faqs/us-general.html), [Budget FAQs](https://www.budget.com/en/customer-care/faqs/global/cars) and [Hertz support hub](https://www.hertz.com/supporthub/) informed the choice of topics. Review the sample terms before using them with customers.

Add a row with a unique `question`, a `topic`, and an `aliases` list. Use `sources` for exact quotes from current customer policy pages, or `answer` for a standalone public FAQ. Set `location` for branch-specific guidance. Set `popular` to true for a featured question. Never put private data or internal instructions in this file.

Ask VK checks the local FAQ library first in both modes. A matching entry returns its answer and numbered evidence without calling the model or vector providers. Missing, changed or staff-only quotes disqualify that entry. Other questions continue to policy retrieval. Editing the FAQ file requires no Pinecone sync. Run `python -m pytest -q` to check the catalog after editing.

## Settings and access

Copy `.env.example` to `.env` only if the latter does not exist. Run `python -m vk.check` to check credential presence and index host format. Restart Streamlit after editing the environment. Existing environment variables take precedence.

- Local search is the default. With Langfuse credentials, local questions produce redacted telemetry. Leave the tracing keys unset for offline use.
- Set a strong `VK_STAFF_PASSWORD` locally to enable the staff demo through the Customer menu. Blank disables staff login. Staff cases and manuals in this public repository are fictional. The role gate limits in-app retrieval and clears chat on role changes. Use organizational sign-in, server-side group membership, access logging and rate limiting before exposing a real corpus. The dashboard is public demo data.
- Keep real documents and their manifest in the ignored `private/` directory. Never commit keys, production records, traces or confidential screenshots. Review vendor permissions and retention before processing private data. Hosted mode sends document text to Voyage, vectors and metadata to Pinecone, and selected excerpts and questions to OpenRouter. Default tracing records opaque passage identifiers, counts, model information and decisions. Keep `VK_TRACE_CONTENT=false` to omit customer input and answer text. Staff text stays excluded.
- Streamlit Community Cloud can run `app.py` from the repository with Python 3.12 and `requirements.txt`. Set required environment values as top-level secrets. Keep the demo local until access controls and usage limits are in place. No deployment is required to test it.

## Optional hosted retrieval

1. Configure `VOYAGE_API_KEY`, `PINECONE_API_KEY`, `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`. Use the data host of a 1024-dimensional cosine index for `PINECONE_HOST`. If you need a new index, `python -m vk.provision` creates or reuses vk-rental in AWS us-east-1 and updates that setting. Cloud operations may incur charges.
2. Run `python -m vk.cloud` after changing documents or the embedding configuration. It fetches existing IDs and uploads only missing vectors in a content-addressed namespace. Old namespaces are retained. Review and retire them under your retention policy.
3. Set `VK_MODE=hosted` and restart. A provider failure stops the request and shows an availability message. To use local retrieval again set `VK_MODE=local`. Provider settings include [Voyage embeddings](https://docs.voyageai.com/docs/embeddings), [Voyage reranking](https://docs.voyageai.com/docs/reranker), [Pinecone](https://docs.pinecone.io/guides/data/upsert-data) and [OpenRouter usage accounting](https://openrouter.ai/docs/guides/guides/usage-accounting).
4. To trace, configure `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and the regional `LANGFUSE_BASE_URL`. The application uses the [Langfuse Python SDK](https://langfuse.com/docs/observability/sdk/instrumentation) with one chain per question, a random session per chat and nested retrieval, guardrail, embedding and generation steps when applicable. Inspect **vk-policy-answer** under Traces. Use Sessions to follow a conversation. The hosted generation records the instruction version, model, token counts, selected IDs and returned cost when available. Provider errors are sanitized. Custom instrumentation limits payloads sent from the LangChain prompt and HTTP adapters.
5. Run `python -m vk.smoke` for one synthetic local question with a live trace readback. Add `--hosted` to index the sample corpus and exercise all providers. The verification uses Langfuse v2 observations and checks session grouping, nesting and citations.

## Documents

Create `private/manifest.json` as an array. Each entry needs all fields shown below.

```json
[{"id":"local-return","title":"Return checklist","file":"returns.pdf","role":"staff","location":"All","kind":"manual","version":1}]
```

Use a unique ID, an increasing integer version, role `customer` or `staff`, and location `All`, `Midway`, `Downtown` or `O'Hare`. Only the highest version per ID and location is searchable. Use a controlled manifest. Only operators should edit it. Source files must stay inside the manifest directory. PDF pages are physical pages. Word, Markdown and text files use logical pages separated by a standalone `---` line or form feed. Word headings, tables and Markdown sections are extracted. Convert Word files to PDF when physical page numbering matters. Scans need OCR before ingestion. Local changes are read on the next question.

## Search and safeguards

The default local setting comes from the saved comparison. Local vector search uses sparse word and character features with an optional domain synonym map. It is a lightweight baseline for semantic search. Hosted search uses Voyage vectors. Both filter by role and location, then combine up to 20 candidates per channel with BM25 using reciprocal rank fusion with constant 60. The reranked configuration selects four passages. Local reranking rewards sentence and heading overlap. The hosted reranker uses Voyage. The selector compresses context to candidate quotes. OpenRouter can select sentence IDs only. The renderer checks the IDs against the original documents and emits literal quotes with source references.

Clarification, refusal, class filters and conflict checks are conservative heuristics. Numeric contradictions with matching sentence structure trigger review. Differently phrased conflicts, unfamiliar vocabulary and complex conditions can still be missed. Review the source before acting. The demo does not place or amend real reservations.

## Data and reproducibility

```powershell
python -m vk.ledger
python -m pytest -q
python -m vk.evaluate
```

The first command uses the fixed fleet catalog to regenerate daily, reservation and maintenance records for January 1 through December 23, 2026. Final overnight rentals return on December 24. It creates two uncompressed copies in `exports/` for use in spreadsheets. The seeded generator gives each of 96 vehicles one daily state. The ledger includes 5,789 completed rentals. The daily CSV is sorted by date and vehicle. Each vehicle-day has a unique record ID. Each rental keeps one reservation number and quoted daily rate across its occupied days. Synthetic rates vary with branch, vehicle class, pickup season, weekend demand, lead time and duration. Expenses include a vehicle-specific daily allocation, four cents per mile, turnover on pickup and service cost at work start.

Under **Overview → View filtered records**, choose **Unique rentals** to download one row per completed rental or **Daily fleet** to include availability and service days. Filtered rental totals cover only the selected days, even when the original pickup or return date falls outside the range. Currency columns in the CSV retain cents. Rental expenses exclude available and service days. Use Daily fleet for the full operating cost.

Canceled quotes have no rental charge. The generator excludes cancellation penalties, taxes and optional products. Rentals count distinct agreements touching the filter range. Utilization divides rented vehicle days by all vehicle days including service. Availability is a snapshot at the range end.

The evaluation regenerates `evaluation/results.json` and `evaluation/report.md` using only the sample policies. All six configurations use the same 20 development cases. The app reads the selected configuration from the saved run. Local timings vary. Precision@4 and exact quote support answer different questions. The results do not establish production relevance or model accuracy.

For a separate paid benchmark run `python -m vk.evaluate --hosted`. This compares Voyage 4 and 4 Lite, reranking, chunk sizes and prompt instructions across 120 cases. Hosted results are written under ignored `evaluation/hosted/`. Supply your contracted Voyage USD per million token rates to estimate those costs. Unknown prices are flagged. Pinecone storage, reads, writes and Langfuse billing are outside those estimates.
