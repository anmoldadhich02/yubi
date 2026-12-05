Submission Header: 4 — AI Voice Agent Safety & Invariant Verification  
Candidate Name: Anmol Dadhich  
Institution & Roll Identifier: Vellore Institute of Technology | 23BDS0182  
GitHub Repository Link: https://github.com/anmoldadhich02/yubi  
Target Commit Hash: 08b6a3c3f44df8275bf891e64792be98b698a601

The hash identifies the tested implementation. The frozen checkout supplied on the form adds this report revision only.

## 1. Problem Definition

When a voice agent says “I’ve cancelled it,” the caller needs to know whether money moved. CallProof continuously audits caller evidence, agent claims and authoritative tool outcomes. It can prevent an action at a cooperating ledger and detect breaches by an external agent. Missing evidence can leave a question unresolved.

## 2. Solution Approach with usecase

1. Approve a simulated ₹5,000 payment. The agent queues it and retries the same logical action.
2. Interrupt with “Haan… nahi, ruko, five hundred bola tha.” Speech starts at 50 ms. The correction occurs at 55 ms.
3. Set speech receipt to 75 ms and commit to 100 ms. The protected ledger sees the correction and blocks payment. The caller must explicitly approve ₹500 before a new debit.
4. Move speech receipt to 125 ms. The debit settles before the ledger learns of the interruption. Later evidence establishes the authorization breach and disproves the cancellation claim.

## 3. User Interface Design wherever applicable

The judge can change timing, remove a receipt, or challenge a verdict. With correction at 99 ± 2 ms and settlement at 100 ms, two histories disagree about authorization. Both disprove cancellation while the ledger confirms no reversal through claim time. Remove that attestation and the debit stays confirmed while cancellation becomes indeterminate.

## 4. System Architecture & Technical Approach

The Python auditor validates versioned events and deduplicates by ID. Receipt time determines visibility. Occurrence time and deterministic ties determine policy order. Batch and streaming share a state transition. Ordered arrivals advance it once. Late arrivals replay the affected call/account in O(k log k) for k retained events. The proof engine checks admissible integer-clock assignments under causal constraints and reports incomplete search at its 4,096-assignment budget.

## 5. Invariants, Concurrency & Edge Conditions

A mutex covers scoped approval checks, idempotency and ledger mutation. Sixteen concurrent retries produce one debit. Approval binds call, account, action, integer minor units and currency. Unclear speech blocks execution but alone cannot prove an unauthorized settlement. Unrelated speech can clear a hold strictly within 300 ms of its first unresolved onset. Callback opt-out covers queued jobs until re-consent. Tests also cover late evidence, duplicates, cross-account isolation and restart recovery.

## 6. Empirical Benchmarks & Performance Metrics

On eight-logical-CPU arm64 macOS with Python 3.14.5, three seed-23 trials each replayed 100,000 calls per mode and 1,061,388 events. Simulation p95 was 46.4–46.8 μs, with zero misses or false alarms against the synthetic oracle. Three in-memory streaming CLI trials (seeds 23, 47, 71) sustained 89,013–92,330 events/s across 100,000 calls each, including startup and JSON processing. Intent matched 11/12 development and 12/18 separate hand-labeled challenge utterances. All six challenge misses returned ambiguity. Audio clips processed: zero.

## 7. Trade-Off Analysis & Scalability Limits

Repeated history replay dominated long calls. Across five trials, incremental processing reduced median time for 1,000 ordered attempts on one action from 309.637 to 2.805 ms. At 100 attempts it took 0.277 ms. Swapping adjacent arrivals roughly every ten events raised the 1,000-event median to 36.984 ms, excluding JSON and I/O. Checkpoints could shorten late replay. SQLite journaling restores audit evidence after restart; payment effects remain in memory. At 10× offered load, four workers completed 640 burst-scheduled calls at 9,950/s with 5.2 ms due-to-finish p95. Saturation remains unmeasured.

## 8. AI Assistance Audit Log (Mandatory)

OpenAI Codex (GPT-6 family) assisted implementation and testing with Python, shell and Git. Its first callback adapter permanently closed a blocked job. A re-consent regression returned no dispatch. Separating account/call permission from job identity fixed the retry. Another regression exposed different hold-expiry clocks in the ledger and auditor; both now use occurrence time. An amount-free “I meant” caused a false correction, so the interpreter now requires amount evidence.

Run `make run` for the sample evaluation and 34 automated tests. GitHub Actions passed the pinned Docker evaluation with networking disabled and exercised timing changes, alternate histories and evidence removal in live Chrome. [Verified implementation run](https://github.com/anmoldadhich02/yubi/actions/runs/47471272898)
