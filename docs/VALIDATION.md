# Validation record

The local Windows run used Python 3.12 and the synthetic corpus. Thirteen pytest cases passed. They cover the daily ledger, revenue reconciliation, document versions, path and role checks, Word extraction, chunk overlap, conflicts, unsupported questions, the reference benchmark, a mocked hosted exchange, a follow-up and Streamlit interactions.

Headless Chrome exercised the dashboard, the suggested two-document question and the evaluation page. The screenshots use a 1440 by 1030 desktop view and a 390 by 844 phone viewport. The phone view was emulated.

A local retrieval request was sent to Langfuse with a random session ID. The v2 observations API returned a chain with retriever and guardrail children. The test checked both citations and absence of the raw question. Use the smoke command in the README to repeat this check with your own project.

The hosted adapters have a simulated contract test. No paid model benchmark is represented by the bundled results. The development set is small and was used during tuning. Collect independent paraphrases, conflicting terms and time-bound exceptions before deciding on production thresholds.
