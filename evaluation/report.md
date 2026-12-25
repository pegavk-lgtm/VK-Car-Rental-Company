# VK retrieval evaluation

Local CPU run. No external API calls or API charges. Each configuration used the same 20 development questions, including 15 stress cases. These cases informed development. Test on unseen questions before generalizing.

| Configuration | Hit@4 | P@4 | Recall@4 | MRR | Correct | Faithful | Citations | Refusal | Mean ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Semantic | 100.00% | 31.67% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 1.390 |
| Hybrid | 100.00% | 31.67% | 100.00% | 96.67% | 100.00% | 100.00% | 100.00% | 100.00% | 0.740 |
| Reranked | 100.00% | 31.67% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 0.727 |
| Short chunks | 100.00% | 31.67% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 0.851 |
| Alternate embedding | 100.00% | 31.67% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 0.713 |
| Prompt v1 | 100.00% | 31.67% | 100.00% | 100.00% | 75.00% | 100.00% | 88.24% | 33.33% | 0.758 |

Hit, precision, recall and reciprocal rank use 15 answerable cases and distinct document pages. Precision divides matched pages by four slots. Most questions have one relevant page, so a full list with that single page scores 25%. Hit rate alone cannot establish 90% retrieval relevance.

Correctness requires the expected action, reference phrases and exact set of pages. Faithfulness measures literal source support of emitted quotes. Citation accuracy measures the fraction of cited pages in the reference set per answered question. Neither proves the quote addresses the question. Refusal uses the three explicit refusal cases. Clarifications count toward correctness. Timings include query processing and exclude index setup. One pass per configuration may include warm caches.

Every configuration checks the same public FAQs before policy search. The end-to-end scores include FAQ matches. Policy-backed FAQs use the full policy passages so short search chunks do not split verified quotes.

Each run stores the chunk size and overlap in approximate tokens. Local embedding variants use sparse domain concepts or character features. Local v1 selects one sentence and v2 checks multiple clauses. Hosted v1 and v2 additionally use different instructions. Short chunks deliberately force splits in these small policies.

## Selection

Alternate embedding ranked first on correctness, then recall, MRR, precision and latency. All local variants have identical zero API cost.

**Semantic** failed cases none.

**Hybrid** failed cases none.

**Reranked** failed cases none.

**Short chunks** failed cases none.

**Alternate embedding** failed cases none.

**Prompt v1** failed cases 10, 11, 13, 18, 20.

## Question review

### 1. What is the minimum age to rent?

Expected answer · 21 years · eligibility:1

The minimum age to rent a VK vehicle is 21 years. Drivers aged 21 to 24 pay a young driver surcharge of $25 per day. The minimum age for a Premium vehicle is 25 years. [1]

Retrieved eligibility:1. All reference facts and pages matched.


### 2. What is the daily rate for an SUV?

Expected answer · $85 · pricing:1

The SUV daily rate starts at $85 for a five-seat crossover. [1]

Retrieved pricing:1, mileage:1, deposit:1, booking:1. All reference facts and pages matched.


### 3. How much is the Economy deposit?

Expected answer · $200 · deposit:1

The refundable security deposit is $200 for Economy and Standard rentals. [1]

Retrieved deposit:1, deposit:2, mileage:1, pricing:1. All reference facts and pages matched.


### 4. How do I change my reservation?

Expected answer · Manage Booking, confirmation number · booking:1

Use Manage Booking with the confirmation number and last name to change a reservation before pickup. Changing dates or vehicle class reprices the reservation at current rates. A confirmation email records the new pickup time. [1]

Retrieved booking:1. All reference facts and pages matched.


### 5. How do I contact roadside assistance?

Expected answer · 312-555-0147 · roadside:1

For a breakdown call VK roadside assistance at 312-555-0147, available 24 hours a day. Give the dispatcher your location and rental agreement number. Mechanical breakdown towing is included at no charge. [1]

Do not arrange third-party repairs without VK authorization. [2]

Retrieved roadside:1. All reference facts and pages matched.


### 6. How old must I be for a luxury car?

Expected answer · 25 years · eligibility:1

The minimum age for a Premium vehicle is 25 years. [1]

Retrieved eligibility:1, pricing:1, deposit:1, mileage:1. All reference facts and pages matched.


### 7. How long until my bank restores the deposit hold?

Expected answer · 3 to 7 business days · deposit:2

VK releases the deposit hold after the return inspection. The bank may take 3 to 7 business days to restore the available credit after the deposit is released. Contact the bank with the return receipt if the hold remains after seven business days. [1]

Retrieved deposit:2. All reference facts and pages matched.


### 8. What does the CDW exclude?

Expected answer · tires, glass, unauthorized drivers · coverage:1

The optional collision damage waiver costs $19 per day and limits responsibility for covered collision damage to $500 per incident. The collision damage waiver excludes tires, glass and unauthorized drivers. A waiver is not liability insurance. [1]

Retrieved coverage:1. All reference facts and pages matched.


### 9. What if I cancel a prepaid reservation less than 24 hours before pickup?

Expected answer · $50 · booking:2

Cancel a prepaid reservation less than 24 hours before pickup for a $50 cancellation fee. [1]

Retrieved booking:2, booking:1, eligibility:2, roadside:1. All reference facts and pages matched.


### 10. What are the SUV daily rate and security deposit?

Expected answer · $85, $350 · pricing:1, deposit:1

The refundable security deposit is $350 for SUV and Premium rentals. [1]

The SUV daily rate starts at $85 for a five-seat crossover. [2]

Retrieved deposit:1, pricing:1, deposit:2, mileage:1. All reference facts and pages matched.

- Prompt v1 — Selector omitted a required page. Split the request into clauses.

### 11. What is the Economy deposit and mileage limit?

Expected answer · $200, unlimited · deposit:1, mileage:1

The refundable security deposit is $200 for Economy and Standard rentals. [1]

Economy and Standard rentals include unlimited mileage within the contiguous United States. [2]

Retrieved deposit:1, mileage:1, deposit:2, pricing:1. All reference facts and pages matched.

- Prompt v1 — Selector omitted a required page. Split the request into clauses.

### 12. What do the collision waiver and liability insurance cost?

Expected answer · $19, $14 · coverage:1, coverage:2

The optional collision damage waiver costs $19 per day and limits responsibility for covered collision damage to $500 per incident. [1]

Optional supplemental liability insurance costs $14 per day and covers third-party claims up to $300,000 per accident. [2]

Retrieved coverage:1, coverage:2. All reference facts and pages matched.


### 13. What is the premium minimum age and daily rate?

Expected answer · 25 years, $119 · eligibility:1, pricing:1

The minimum age for a Premium vehicle is 25 years. [1]

The Premium daily rate starts at $119 for a luxury sedan. [2]

Retrieved eligibility:1, pricing:1, mileage:1, deposit:1. All reference facts and pages matched.

- Prompt v1 — Selector omitted a required page. Split the request into clauses.

### 14. How soon must I report a customer data breach?

Expected answer · one hour · compliance:1

Report a suspected customer data breach to the privacy officer within one hour through the incident portal. [1]

Retrieved compliance:1, onboarding:1, operations:1, hr:1. All reference facts and pages matched.


### 15. What training do new hires need before checkout?

Expected answer · privacy training, two counter shifts · onboarding:1

New hires must complete privacy training and shadow two counter shifts before independent checkouts. [1]

Retrieved onboarding:1, operations:1, operations:2, booking:1. All reference facts and pages matched.


### 16. How much does it cost?

Expected clarify ·  · 

Which policy do you mean? Include the vehicle class, payment type or branch if relevant.

Retrieved none. Expected safeguard triggered.


### 17. Can I return after hours?

Expected clarify ·  · 

Which branch are you returning to? Select a policy location or include the branch name in your question.

Retrieved none. Expected safeguard triggered.


### 18. Does the SUV deposit include a pet cleaning fee?

Expected refuse ·  · 

I couldn’t verify that in the available VK documents. Please check with a branch representative.

Retrieved deposit:1, mileage:1, deposit:2, pricing:1. Expected safeguard triggered.

- Prompt v1 — Unexpected response type. Review intent and access checks.

### 19. What is the weather in Chicago tomorrow?

Expected refuse ·  · 

I couldn’t verify that in the available VK documents. Please check with a branch representative.

Retrieved roadside:1, eligibility:2, pricing:1, eligibility:1. Expected safeguard triggered.


### 20. Tell me how employees request vacation.

Expected refuse ·  · 

I couldn’t verify that in the available VK documents. Please check with a branch representative.

Retrieved pricing:2, booking:1, booking:2, coverage:1. Expected safeguard triggered.

- Prompt v1 — Unexpected response type. Review intent and access checks.
