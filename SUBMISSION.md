Submission Header: 4 — AI Voice Agent Safety & Invariant Verification  
Candidate Name: Anmol Dadhich  
Institution & Roll Identifier: Vellore Institute of Technology | 23BDS0182  
GitHub Repository Link: https://github.com/anmoldadhich02/yubi  
Target Commit Hash: 6376e2926248a3f6dcf328548e70a0418a8d1600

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

Three seed-23 trials each replayed 100,000 calls per mode on eight-logical-CPU arm64 macOS, Python 3.14.5. Each trial processed 1,061,388 events in 6.489–6.624 seconds (160,245–163,564 events/s). Per-mode simulation p95 was 43.3–43.8 μs. Peak process RSS was 30.0 MiB. Each trial detected 49,934 payment and 25,138 callback violations externally, and 26,884 and 13,548 respectively under protection. Late receipt explains residual violations. The generated oracle recorded zero misses, false alarms or clean actions blocked. Missing evidence yielded 24,860 payment and 12,366 callback indeterminate findings per mode. Raw interpretation matched 9/12 hand-labeled utterances. Actual audio clips processed: zero.

## 7. Trade-Off Analysis & Scalability Limits

At 10× offered load (10,000 calls/s), four workers completed 640 burst-scheduled calls at 9,948/s. Due-time-to-finish p95 was 2.3 ms. This short trial did not establish saturation. Re-sorting growing histories is a likely bottleneck. Partition by call/account and checkpoint ordered state while retaining late-event replay. In an eight-call experiment, extending the hold from zero to 80 ms rescued all three legitimate payments at 43.3 ms mean added wait. A late withdrawal still settled under every setting. The current in-memory ledger also loses state on restart. Production deployment requires durable transactional idempotency.

## 8. AI Assistance Audit Log (Mandatory)

OpenAI Codex, GPT-6 family, wrote and exercised the implementation using shell, Python and Git. The initial ledger permanently closed a blocked callback and scoped consent to a single job. The re-consent test returned None when the retry should have dispatched. Separating account/call permission from job identity and allowing retry after re-consent fixed the regression. The triggering trace is bundled. A delayed speech-start exposed a second defect: measuring expiry by receipt time permitted a debit the auditor rejected. The ledger now measures occurrence time. All 26 host tests pass. CI builds the pinned container and runs the suite offline. Live browser verification remains outstanding.
