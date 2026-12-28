# Durable Workflow Lab

**Python · SQLite transactions · lease fencing · fault injection · idempotent effects**

An executable software-engineering challenge about ambiguous outcomes in retryable job processing. A local job database and an independent simulated provider database represent two durability boundaries. The objective is to recover from response loss and worker crashes without duplicating externally visible effects or allowing stale workers to overwrite newer state.

## Run

Python 3.10 or later; standard library only.

```sh
python -m unittest discover -s tests -v
python evaluate.py --candidate reference
python evaluate.py --candidate defective
```

The 18 unit and integration tests pass locally. The reference candidate passes both fault scenarios, and the intentionally defective per-attempt-key candidate fails both (expected exit status 1). The benchmark uses only synthetic data.

## Design

```mermaid
stateDiagram-v2
    [*] --> Pending: submit
    Pending --> Leased: atomic claim
    Leased --> Leased: expiry / new fence
    Leased --> Pending: retry with delay
    Leased --> Done: matching live lease
    Done --> [*]
```

A claim runs inside an SQLite immediate transaction, incrementing a monotonic fencing token. Completion and retry use conditional updates that reject stale or expired leases. Submissions are deduplicated by stable job ID, with conflicting payloads rejected. A separate provider ledger atomically deduplicates effects by logical job ID.

The provider can commit successfully and then lose its response. The worker cannot infer failure from that timeout. Retrying with the same logical key returns the existing result. A process crash between provider commit and local completion is handled by reclaiming the expired lease and repeating the idempotent call.

## Evaluation challenge

The defective policy derives the external idempotency key from both job ID and lease fence. The fence changes on each claim, causing a retry to appear to be a different logical operation. Fixing that distinction is essential.

| Scenario | Reference effects | Defective effects |
| --- | ---: | ---: |
| Response lost after durable commit | 1 | 2 |
| Worker crashes after effect | 1 | 2 |

The evaluator checks both job completion and the independent provider's actual effect count. Passing an output-only assertion would not establish safety. Further tests cover concurrent claims and provider requests, stale-worker writes, delayed retries, conflicting payloads, persistence across database reopen, and invalid lease settings.

## Guarantees and limitations

- Atomic local state transitions, one current lease, and conditional fencing.
- At-most-one simulated provider effect per stable job key, assuming the provider honors its idempotency contract.
- Recovery under the modeled timeout and crash conditions, with a deterministic injected clock.
- No live payment operations, external services, or production data.

This is not a general exactly-once delivery guarantee. SQLite serializes local writers, and the two databases do not share a transaction. A production implementation would require trusted clocks or server-side lease timestamps, backoff and retry budgets, reconciliation for ambiguous states, operational monitoring, migration testing, and an appropriate distributed storage and provider contract. A real evaluation system must isolate arbitrary candidate code; this exercise executes only its included trusted reference and defective policies.

This is an AI-assisted portfolio engineering demonstration, not a claim of prior client or production work.
