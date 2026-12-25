# Implementation plan

1. Isolate a Python 3.12 project. Generate a fixed seed fleet ledger and fictional policy library with version and access metadata. Reconcile charges, occupancy and service events.
2. Read text, Markdown, DOCX and PDF pages. Reject missing permissions. Split within sections. Deduplicate by identity and content. Rebuild a versioned snapshot when the corpus changes.
3. Implement local domain embeddings and a hosted LangChain pipeline with Voyage, Pinecone and OpenRouter. Apply access filters before retrieval. Fuse BM25 and vector ranks, rerank candidates, check support, then quote only verified source sentences. Instrument hosted runs with Langfuse.
4. Author 20 reference cases before benchmarking. Compare retrieval, chunk boundaries, embedding and prompt variants. Report measured results and limits. Choose the default using quality, latency and cost.
5. Build responsive Streamlit views with Plotly charts, filters, conversational evidence and evaluation drilldowns. Test the pages and capture real screenshots.
6. Package setup instructions, deployment settings, test results and a short demo script. Keep imported documents, credentials and traces private.

## Architecture

```mermaid
flowchart LR
  UI[Streamlit] --> Metrics[Pandas metrics] --> Ledger[(Synthetic CSV)]
  UI --> Gate[Role and query checks]
  Gate --> Search[Hybrid search]
  Search --> BM[BM25]
  Search --> Vec[Local vectors or Voyage and Pinecone]
  BM --> RRF[Fusion and reranking]
  Vec --> RRF
  RRF --> Evidence[Evidence checks]
  Evidence --> LLM[Local selector or LangChain and OpenRouter]
  LLM --> Validate[Citation validation] --> UI
  Gate -.-> Trace[Langfuse]
  LLM -.-> Trace
  Golden[Golden cases] --> Gate
  Golden --> Report[Evaluation records] --> UI
```

## Data flow

```mermaid
flowchart TD
  A[Manifest and files] --> B[Extract pages and sections] --> C[Clean and chunk] --> D[Snapshot with version and role]
  D --> E[Embedding index]
  D --> F[Lexical index]
  G[Seeded generator] --> H[Vehicles and reservations]
  H --> I[Daily rental and maintenance ledger]
  I --> J[Date and branch filters] --> K[Plotly views]
```

## Repository layout

- app.py and assets/ hold presentation and branding.
- vk/ contains ingestion, search, providers, evaluation and accounting logic.
- data/ holds synthetic operating data and policies.
- evaluation/ holds references, measured runs and the generated report.
- tests/ contains unit and integration checks.
- docs/ contains design decisions, screenshots and the demo script.
- .streamlit/ and requirements.txt configure deployment.
