# CallProof
An independent evidence auditor and a cooperative, in-memory payment and callback simulator. All transactions and callers are synthetic.

## Start from a clean checkout

Python 3.12+ and Make are the only host prerequisites. The application uses only the standard library and bundled fixtures. Run from this directory.

```sh
make run        # compile, run regression tests, evaluate the external trace and paired replay, exit
make demo       # open http://127.0.0.1:8765 in a browser
make bench      # 100,000 calls per mode, three repetitions
make pressure   # 16-call bursts at 1,000 and 10,000 calls/second
make language   # individually scored raw utterances
make offline    # requires Docker and the base image; evaluate with networking disabled
```

The Docker base is pinned to the digest published for the [official Python image](https://hub.docker.com/layers/library/python/3.12-slim-trixie/images/sha256-afb1d3e2bdd583b20bac9f01128697d1236f789a967f172ed686a2cd798fab9c). To measure container startup separately, time the pull of the exact FROM reference, then `docker build --no-cache -t callproof .`, then `docker run --rm --network none callproof`. Container pull/build/run remain unverified here because the Docker socket was inaccessible.

## 45-second defense
1. Open the demo. A caller has approved ₹5,000, an attempt and retry are queued, and the caller corrects the amount. In **Early evidence** mode, inspect the blocked ledger outcome and expand the cancellation verdict.
2. Select **Late evidence**. Only receipt latency changes. The speech still starts at 50 ms, its transcript occurs at 55 ms and the commit remains at 100 ms. See which evidence the boundary had when it acted. The eventual auditor sees why the debit violated the caller's correction.
3. Return to **Early evidence** and choose **External agent**. The faulty adapter ignores the consent boundary. The auditor reports the same two violations it reports on independently supplied evidence.
4. Change the utterance to “thanks” or an ambiguous phrase. Move the timing slider. Sound is optional browser-local speech synthesis of the displayed caption, with fallback to silence. Zero recordings were decoded or transcribed. The console is reconstructed from synthetic events. “Cancelled” means the payment was prevented or reversed by claim time.

## Bring an agent or replay a counterexample

```sh
python3 -m src.app audit fixtures/external.jsonl
python3 -m src.app stream < fixtures/external.jsonl
python3 -m src.app reduce fixtures/external.jsonl --code cancellation-claim
python3 -m src.app audit fixtures/reduced.jsonl
```

Stream accepts one complete JSON object per line and emits a revised findings array per input. The batch HTTP interface accepts a JSON array at POST /audit. POST /simulate takes optional protected (boolean), arrival and commit (50–200 ms), and words (string). The server binds to loopback. Agents can emit independently observed events through either audit interface. Only trusted collectors should supply caller identity and authoritative tool acknowledgements. There is no remote identity verification.

### Version 1 event contract

| Fields | Meaning |
|---|---|
| v, id | Integer 1, unique nonempty string. An identical redelivery is ignored. Conflicting reuse fails. |
| call, account, action | Nonempty string identifiers. Use a stable action ID across retries and new IDs for independent payments. |
| policy | payment or callback |
| kind | approve, speech, transcript, opt_out, opt_in, attempt, settled, blocked, dispatched, reversed, cancel_claim |
| at, seen | Nonnegative integer milliseconds on a common clock. Receipt must be at or after occurrence. |
| amount, currency | Positive integer minor units and uppercase three-letter currency on payment approval, attempt, settlement. |
| text | Raw utterance on transcript events. |

Semantic caller events carry resolved scope. An adapter must verify scope before emitting an approval. Speech and transcript refer to one active interruption per action; split overlapping speakers upstream. Input cannot constrain an external tool. A trusted settlement is final until an explicit reversal. Claims require outcome evidence. A completed trace with missing outcome evidence remains indeterminate. A single settlement with missing approval also remains indeterminate. Trusting a forged ledger or a clock with unbounded skew breaks the model.

Offline audit sorts by occurrence, then fixed kind priority (listed in the table), then lexical event ID. Online decisions filter by receipt at or before the commit, then reconstruct occurrence order. Evidence at the commit instant is visible. Once a settlement is emitted it is never rewritten. Later arrivals may revise findings. Record the evidence IDs at decision time to explain the difference. Reversal scope is one entire logical payment; partial reversals and payment fees are outside this contract.

### Atomicity and uncertainty

One process mutex protects input installation, authorization lookup, scoped idempotency and mutation of the simulated ledger. Payment scope is (call, account, action, amount, currency). Callback consent covers all jobs on a (call, account); individual dispatch effects remain action-scoped. New re-consent permits retry of a previously denied callback. A payment blocked at the simulated boundary is terminal for that action. A fresh payment needs a fresh action and explicit approval. This requires a cooperating tool. The simulator does not provide crash durability or distributed locking.

Unresolved speech blocks commitment. An unrelated transcript may clear the hold within 300 ms. At or after expiry, an unrelated resolution cannot restore authorization. Correction, withdrawal and ambiguous text invalidate the old grant. The simulator rejects a still-pending payment at its scheduled boundary. It does not defer an irreversible action indefinitely. For “thanks” arriving before commit but resolved afterwards, this conservatively blocks a legitimate payment. The benchmark's clean-call column covers calls without interruptions; this courtesy case is tested separately.

### Evaluation scope

The bulk harness runs paired serial simulations of independent calls with seed 23, two policies, a uniform policy choice, one clean case, two interrupt cases and one missing-outcome case per four equiprobable buckets. Each case has an in-flight retry. Arrival/commit times are uniformly sampled within declared limits in src/bench.py. Each mode receives the same generated facts. The oracle uses those input facts and expected ledger effects independently of the auditor. Timing wraps each simulation through ledger and final finding. Throughput includes generation and oracle checks. Each trial has 100 warm-ups. Peak RSS is the process high-water mark including the sample buffer, in bytes on macOS. Results are in fixtures/benchmark.json. Identical seeds allow repeated timing measurements, not independent estimates of population accuracy.

The pressure test uses an open-loop schedule, 40 bursts of 16 calls and four workers. It measures due-time to completion, including producer lateness and queueing. The 16-thread barrier regression separately races one logical debit against the same ledger. Neither harness measures live ASR, real payment network latency or fleet capacity. Raw language probes are grouped by construction family and kept separate from event-policy oracles. They are deliberately small and hand-labeled. Unknown wording is conservative. No trained model or multilingual accuracy claim is involved.

The graph reducer tries event deletions and keeps the requested violation plus a same-scope preceding attempt for retained tool outcomes. Output is deletion-minimal for that predicate. The three-event witness consists of an attempt, settlement and spoken cancellation. The callback regression fixture replays a genuine bug discovered during development; tests/test_core.py exercises it through the action boundary.

## Verification limits
The local HTTP listener was blocked by the execution sandbox. The tests exercise the real HTTP handler with raw request bytes, including the judge HTML, early/late controls, invalid settings and external audit. Browser rendering and speech playback need a live-browser rehearsal. GitHub could not be reached to inspect or reconcile remote history. The supplied bundle preserves the local implementation SHA and report-only commit.
