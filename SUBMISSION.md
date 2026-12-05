Submission Header: 4 — AI Voice Agent Safety & Invariant Verification  
Candidate Name: Anmol Dadhich  
Institution & Roll Identifier: Vellore Institute of Technology | 23BDS0182  
GitHub Repository Link: https://github.com/anmoldadhich02/yubi  
Target Commit Hash: 3141b4bdd4f79050a84eaa4e849b4f623ac270c3

## 1. Problem Definition

A voice agent can say “I’ve cancelled it” after a debit becomes irreversible. At 100,000 calls a day, reviewing recordings alone leaves the financial outcome unresolved. CallProof joins caller evidence, agent statements and authoritative tool outcomes. A cooperating ledger can prevent a debit. An external ledger supplies evidence for retrospective audit. Missing acknowledgements leave the outcome indeterminate.

## 2. Solution Approach with usecase

1. Approve ₹5,000 and queue a simulated payment. A retry references the same logical action.
2. Hear or read “Haan… nahi, ruko, five hundred bola tha.” Speech starts at 50 ms. The transcript becomes meaningful at 55 ms.
3. Put speech receipt at 75 ms and commit at 100 ms. The protected ledger observes the correction and blocks the debit.
4. Move receipt to 125 ms. The original approval is still current in the ledger’s view at commit. The debit settles. Later evidence exposes the authorization violation and false cancellation claim.

A correction invalidates the previous grant. Treating ₹500 as fresh approval would give the agent authority the caller has yet to provide.

## 3. User Interface Design wherever applicable

In the evidence challenge, the ledger puts settlement at 100 ms and the caller clock puts correction at 99 ± 2 ms. Two witness timelines explain why authorization is indeterminate. In both, a complete ledger disproves the spoken cancellation. Removing the reversal-history attestation withdraws that verdict while preserving proof of debit. Removing the settlement receipt makes the debit itself uncertain. The standalone HTML reproduces every available setting offline.

## 4. System Architecture & Technical Approach

The Python standard-library auditor indexes versioned events by ID, rejects conflicting duplicates and orders the available history by occurrence. A deterministic tie rule incorporates evidence arriving exactly at the boundary. For a trace of n events, retrospective sorting costs O(n log n). A separate adapter checks call, account, action, integer amount and currency immediately before inserting a ledger effect. The same auditor evaluates both adapters and each feasible integer-clock assignment in the challenge. Strict causal links exclude impossible histories. A 4,096-assignment limit yields an explicit incomplete result if exhausted. Callback permission spans queued jobs for the same account and call.

## 5. Invariants, Concurrency & Edge Conditions

One mutex covers receipt installation, consent checking, deduplication and mutation. Sixteen concurrent retries at one ledger yield one debit. Unclear intent blocks execution. External settlement remains indeterminate unless independent evidence proves a breach. Receipt time gates visibility. An unrelated resolution strictly within 300 ms of the first unresolved speech occurrence may clear the hold. Expiry cannot restore approval. Tests cover cross-account leakage, late evidence, reversals, missing outcomes and one millisecond either side of commit. The smallest false-cancellation witness retains three events: attempt, settlement and claim.

## 6. Empirical Benchmarks & Performance Metrics

Three seed-23 trials on eight-logical-CPU arm64 macOS, Python 3.14.5, each replayed 100,000 calls per mode and 1,061,388 events. Simulation p95 was 46.4–46.8 μs with zero misses or false alarms against the generated oracle. Three CLI runs, each with a distinct seed and 100,000 calls, sustained 89,013–92,330 events/s including JSON and startup. These used in-memory audit. Raw intent matched 11/12 development and 12/18 separate hand-labeled challenge examples. All six challenge misses returned ambiguity. Audio clips processed: zero.

## 7. Trade-Off Analysis & Scalability Limits

Ordered events now advance one policy transition. Five-trial median for 1,000 ordered attempts on one action fell from 309.637 to 2.805 ms; 100 took 0.277 ms. Swapping adjacent arrivals roughly every ten events raised the 1,000-event median to 36.984 ms. These timings exclude JSON and I/O. Late evidence still requires replay; checkpoints would shorten it. Snapshot costs grow with actions and findings. Optional SQLite journaling restores audit evidence after restart. Payment effects remain in memory. At 10× offered load four workers completed 640 burst-scheduled calls at 9,950/s with 5.2 ms due-to-finish p95. Saturation remains unmeasured.

## 8. AI Assistance Audit Log (Mandatory)

OpenAI Codex, GPT-6 family, wrote and exercised the implementation using shell, Python and Git. The initial ledger permanently closed a blocked callback and scoped consent to a single job. The re-consent test returned None when the retry should have dispatched. Separating account/call permission from job identity and allowing retry after re-consent fixed the regression. The triggering trace is bundled. A delayed speech-start exposed a second defect: measuring expiry by receipt time permitted a debit the auditor rejected. The ledger now measures occurrence time. An amount-free use of “meant” exposed a false correction. Corrections now require amount evidence. All 34 tests pass, including randomized stream equivalence and journal restart. CI exercises the offline image and live browser controls.
