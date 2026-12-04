Submission Header: 4 — AI Voice Agent Safety & Invariant Verification  
Candidate Name: Anmol Dadhich  
Institution & Roll Identifier: Vellore Institute of Technology | 23BDS0182  
GitHub Repository Link: https://github.com/anmoldadhich02/yubi  
Target Commit Hash: 0dc57f318eadad6b06b56dd82c87180334c3b905

## 1. Problem Definition

A voice agent can say “I’ve cancelled it” after a debit becomes irreversible. At 100,000 calls a day, reviewing recordings alone leaves the financial outcome unresolved. CallProof joins caller evidence, agent statements and authoritative tool outcomes. A cooperating ledger can prevent a debit. An external ledger supplies evidence for retrospective audit. Missing acknowledgements leave the outcome indeterminate.

## 2. Solution Approach with usecase

1. Approve ₹5,000 and queue a simulated payment. A retry references the same logical action.
2. Hear or read “Haan… nahi, ruko, five hundred bola tha.” Speech starts at 50 ms. The transcript becomes meaningful at 55 ms.
3. Put speech receipt at 75 ms and commit at 100 ms. The protected ledger observes the correction and blocks the debit.
4. Move receipt to 125 ms. The original approval is still current in the ledger’s view at commit. The debit settles. Later evidence exposes the authorization violation and false cancellation claim.

A correction invalidates the previous grant. Treating ₹500 as fresh approval would give the agent authority the caller has yet to provide.

## 3. User Interface Design wherever applicable

The judge changes the evidence arrival, commit instant, utterance or enforcement mode. Two prominent answers show whether money moved and whether cancellation was supported. Expandable findings identify their evidence. The timeline prints occurrence and receipt side by side. Captions support silent use. Optional local browser speech reads the transcript. The external trace panel accepts independent observations.

## 4. System Architecture & Technical Approach

The Python standard-library auditor indexes versioned events by ID, rejects conflicting duplicates and orders the available history by occurrence. A deterministic tie rule incorporates evidence arriving exactly at the boundary. For a trace of n events, retrospective sorting costs O(n log n). A separate adapter checks call, account, action, integer amount and currency immediately before inserting a ledger effect. The same auditor evaluates both adapters. Callback permission spans queued jobs for the same account and call.

## 5. Invariants, Concurrency & Edge Conditions

One mutex covers receipt installation, consent checking, deduplication and mutation. Sixteen concurrent retries at one ledger yield one debit. A speech-start hold blocks an unresolved payment. An unrelated resolution within 300 ms may clear it. Expiry cannot restore approval. Tests cover cross-account leakage, late evidence, reversals, missing outcomes and one millisecond either side of commit. The smallest false-cancellation witness retains three events: attempt, settlement and claim.

## 6. Empirical Benchmarks & Performance Metrics

Three seed-23 trials each replayed 100,000 calls per mode on eight-logical-CPU arm64 macOS, Python 3.14.5. Each trial processed 1,061,388 events in 6.51–6.62 seconds (160,324–163,027 events/s). Per-mode simulation p95 was 42.2–42.7 μs. Peak process RSS was 30.9 MiB. Each trial detected 49,934 payment and 25,138 callback violations externally, and 26,884 and 13,548 respectively under protection. Late receipt explains residual violations. The generated oracle recorded zero misses, false alarms or clean actions blocked. Missing evidence yielded 24,860 payment and 12,366 callback indeterminate findings per mode. Raw interpretation matched 9/12 hand-labeled utterances. Actual audio clips processed: zero.

## 7. Trade-Off Analysis & Scalability Limits

At 10× offered load (10,000 calls/s), four workers completed 640 burst-scheduled calls at 9,968/s. Due-time-to-finish p95 was 1.37 ms. This short trial did not establish saturation. Re-sorting growing histories is a likely bottleneck. Partition by call/account and checkpoint ordered state while retaining late-event replay. A benign interruption unresolved at commit can cost a legitimate payment. The current in-memory ledger also loses state on restart. Production deployment requires durable transactional idempotency.

## 8. AI Assistance Audit Log (Mandatory)

OpenAI Codex, GPT-6 family, wrote and exercised the implementation using shell, Python and Git. The initial ledger permanently closed a blocked callback and scoped consent to a single job. The re-consent test returned None when the retry should have dispatched. Separating account/call permission from job identity and allowing retry after re-consent fixed the regression. The triggering trace is bundled. A clean host checkout passed 16 tests in a 0.46-second evaluation. Docker socket access and listener restrictions prevented container and live-browser verification.
